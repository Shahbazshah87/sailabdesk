"""The duty officer: a small local language model that questions the weekly list.

It may only look things up with the tools below, and it can only propose. Code, not the model,
decides whether a proposal is allowed: every number it writes must be one it was shown, and a
person still accepts or rejects the result on the website.

Districts are shown as code numbers without names or dates, so the model cannot answer from what
it may have read about real floods.
"""
import json
import re
import urllib.error
import urllib.request

import numpy as np

MAX_LOOKS, MAX_SWAPS, MAX_TRIES = 6, 2, 3
CODE = re.compile(r"\bD\d{1,3}\b")
NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")

SYSTEM = """You are the duty officer at a disaster agency. Every Monday a forecast model lists the districts that should get help. You can help only {k} districts.
Your job: check the list with the tools, then call submit once.
Rules:
- Look at the weakest districts on the list and at strong ones just outside it.
- Swap a district only if the facts clearly show that the one outside is in more danger: river near or above flood level, very heavy rain for that place, or floods upstream. If unsure, change nothing.
- A swap takes one of the weakest districts off the list and puts one from outside in its place. At most {swaps} swaps.
- Use only numbers the tools gave you. Never invent facts.
- Before a tool call, think in at most two short sentences.
- You have {looks} tool calls before you must submit."""

TOOLS = [
    {"type": "function", "function": {"name": "look_at", "description": "All facts about up to three districts, side by side.",
        "parameters": {"type": "object", "properties": {"districts": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 3}}, "required": ["districts"]}}},
    {"type": "function", "function": {"name": "upstream_of", "description": "Districts whose river water flows into this one, with their river level and rain.",
        "parameters": {"type": "object", "properties": {"district": {"type": "string"}}, "required": ["district"]}}},
    {"type": "function", "function": {"name": "find_outside", "description": "The strongest districts that are NOT on the list, by one measure.",
        "parameters": {"type": "object", "properties": {"measure": {"type": "string", "enum": ["river", "rain", "chance"]}}, "required": ["measure"]}}},
    {"type": "function", "function": {"name": "submit", "description": "Finish. Give the swaps (may be empty), each with a reason of one short sentence, and a note of one or two short sentences for the public bulletin.",
        "parameters": {"type": "object", "properties": {
            "swaps": {"type": "array", "maxItems": MAX_SWAPS, "items": {"type": "object", "properties": {
                "take_off": {"type": "string", "description": "a district that is on the list now"}, "put_on": {"type": "string", "description": "a district that is outside the list now"}, "reason": {"type": "string", "maxLength": 200}}, "required": ["take_off", "put_on", "reason"]}},
            "note": {"type": "string", "maxLength": 300}}, "required": ["swaps", "note"]}}},
]


class Desk:
    """What can be known on one Monday. `rows` has one line per district; matrices follow its order."""

    FACTS = {"chance": ("chance of a reported flood, %", 0), "river": ("river forecast, % of flood level", 0), "peak_day": ("day of river peak", 0),
             "rain5": ("rain next 5 days, mm", 0), "rain_ratio": ("rain compared with normal, times", 1),
             "last_week": ("flood reported last week", None), "past": ("flooded weeks per year", 1)}

    def __init__(self, rows, up, k, seed):
        self.rows, self.up, self.k = rows.reset_index(drop=True), up, k
        codes = np.random.default_rng(seed).permutation(len(rows)) + 1
        self.code = [f"D{c}" for c in codes]
        self.at = {c: i for i, c in enumerate(self.code)}
        self.order = list(np.argsort(-self.rows.chance.to_numpy(), kind="stable"))
        self.listed = [self.code[i] for i in self.order[:k]]
        self.shown = {}                                    # code -> facts the model has seen

    def facts(self, code):
        r, out = self.rows.iloc[self.at[code]], {}
        for key, (label, nd) in self.FACTS.items():
            v = r[key]
            if nd is None:
                out[label] = "yes" if v else "no"
            elif v == v:                                   # leave out what is missing
                out[label] = round(float(v)) if nd == 0 else round(float(v), nd)
        if r.get("note"):
            out["staff note"] = str(r["note"])[:300]
        self.shown.setdefault(code, {}).update(out)
        return {"district": code, "rank": self.order.index(self.at[code]) + 1, "on the list": "yes" if code in self.listed else "no", **out}

    def opening(self):
        self.brief = [self.code[i] for i in self.order[:self.k + 3]]
        lines = [f"{f['rank']}. {c}: chance {f.get(self.FACTS['chance'][0])}%, river {f.get(self.FACTS['river'][0], 'no data')}% of flood level, rain {f.get(self.FACTS['rain_ratio'][0], 'no data')} times normal"
                 for c in self.brief for f in [self.facts(c)]]
        return f"The list for this week (help goes to the first {self.k}):\n" + "\n".join(lines[:self.k]) + "\nJust outside the list:\n" + "\n".join(lines[self.k:]) + self._notes()

    def _notes(self):
        n = [f"{c}: {str(t)[:300]}" for c, t in zip(self.code, self.rows["note"]) if t] if "note" in self.rows else []
        return "\nNotes typed by staff:\n" + "\n".join(n) if n else ""

    # ----------------------------------------------------------------- tools
    def look_at(self, districts):
        return [self.facts(c) for c in self._known(districts)[:3]]

    def upstream_of(self, district):
        i = self.at[self._known([district])[0]]
        best = [j for j in np.argsort(-self.up[i])[:4] if self.up[i, j] > 0.05]
        keep = ("district", self.FACTS["river"][0], self.FACTS["peak_day"][0], self.FACTS["rain_ratio"][0], self.FACTS["last_week"][0])
        return [{a: b for a, b in self.facts(self.code[j]).items() if a in keep} for j in best] or "No district drains into this one."

    def find_outside(self, measure):
        v = self.rows[{"river": "river", "rain": "rain_ratio", "chance": "chance"}[measure]].fillna(-1).to_numpy()
        best = [i for i in np.argsort(-v, kind="stable") if self.code[i] not in self.listed][:4]
        return [self.facts(self.code[i]) for i in best]

    def _known(self, codes):
        bad = [c for c in codes if c not in self.at]
        if bad or not codes:
            raise ValueError(f"unknown district {', '.join(map(str, bad)) or '(none given)'}; use codes such as {self.listed[0]}")
        return codes


def wrong_numbers(text, desk, extra=()):
    """Numbers in the text that no fact shown about the districts in that sentence supports."""
    bad = []
    for part in re.split(r"(?<=[.;!?])\s+", text):
        codes = [c for c in CODE.findall(part) if c in desk.shown] or list(extra)
        allowed = {float(v) for c in codes for v in desk.shown[c].values() if not isinstance(v, str)}
        allowed |= {float(desk.order.index(desk.at[c]) + 1) for c in codes} | {float(desk.k)}
        bad += [n for n in NUMBER.findall(CODE.sub(" ", part)) if float(n) not in allowed]
    return bad


def problems(desk, swaps, note):
    """Reasons to send a submission back. An empty list means it may be shown to a person."""
    out, gone, new = [], set(), set()
    for s in swaps[:MAX_SWAPS]:
        a, b = s.get("remove"), s.get("add")
        if a not in desk.listed or a in gone:
            out.append(f"{a} is not on the list, so it cannot be removed.")
        elif b not in desk.at or b in desk.listed or b in new:
            out.append(f"{b} cannot be added.")
        elif b not in desk.shown:
            out.append(f"Look at {b} with a tool before adding it.")
        elif n := wrong_numbers(s.get("reason", ""), desk, (a, b)):
            out.append(f"These numbers in the reason for {b} do not match the facts: {', '.join(n)}.")
        gone.add(a), new.add(b)
    if n := wrong_numbers(note, desk):
        out.append(f"These numbers in the note do not match the facts of the district in the same sentence: {', '.join(n)}.")
    if ghosts := [c for c in CODE.findall(note) if c not in desk.at]:
        out.append(f"Unknown district in the note: {', '.join(ghosts)}.")
    return out


def ask(messages, url="http://127.0.0.1:8081", tools=TOOLS, choice="auto", limit=600, seed=0):
    body = {"messages": messages, "tools": tools, "tool_choice": choice, "temperature": 0, "seed": seed, "max_tokens": limit,
            "cache_prompt": True, "chat_template_kwargs": {"enable_thinking": False}}
    q = urllib.request.Request(f"{url}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(q, timeout=600) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code != 500:
            raise
        return {"choices": [{"message": {"content": "", "broken": True}}]}      # an answer cut off or not readable as a tool call


def work(desk, ask=ask, looks=MAX_LOOKS):
    """One Monday's shift. Always returns a legal result; a bad proposal ends as 'no change'."""
    talk = [{"role": "system", "content": SYSTEM.format(k=desk.k, swaps=MAX_SWAPS, looks=looks)}, {"role": "user", "content": desk.opening()}]
    steps, used, tries, tokens = [], 0, 0, 0
    result = {"swaps": [], "note": "", "accepted": False}
    while tries < MAX_TRIES and len(steps) < looks + 2 * MAX_TRIES:
        last = used >= looks
        reply = ask(talk, choice="required" if not last else {"type": "function", "function": {"name": "submit"}},
                    tools=TOOLS[-1:] if last else TOOLS)
        tokens += reply.get("usage", {}).get("completion_tokens", 0)
        msg = reply["choices"][0]["message"]
        calls = msg.get("tool_calls") or []
        if not calls:
            tries += 1
            if msg.get("broken"):
                talk.append({"role": "user", "content": "Your last answer could not be read. Try again and keep it short."})
            else:
                talk += [{"role": "assistant", "content": msg.get("content") or ""}, {"role": "user", "content": "Use a tool, or call submit."}]
            steps.append({"tool": None, "problem": "unreadable" if msg.get("broken") else "no tool call"})
            continue
        c, thought = calls[0], (msg.get("content") or "").strip()
        name, step = c["function"]["name"], {"tool": c["function"]["name"]} | ({"thought": thought} if thought else {})
        try:
            args = json.loads(c["function"]["arguments"] or "{}")
        except ValueError:                                     # cut off: keep it out of the talk, or every later try fails too
            tries += 1
            talk.append({"role": "user", "content": "Your last answer was cut off. Try again and keep it short."})
            steps.append(step | {"problem": "unreadable"})
            continue
        try:
            step["input"] = args
            if name == "submit":
                swaps, note = [{"remove": s.get("take_off"), "add": s.get("put_on"), "reason": str(s.get("reason") or "")} for s in args.get("swaps") or []], str(args.get("note") or "")
                wrong = problems(desk, swaps, note)
                if not wrong:
                    result.update(swaps=swaps[:MAX_SWAPS], note=note, accepted=True)
                    steps.append(step)
                    break
                tries, step["problem"], out = tries + 1, wrong, "Not accepted. " + " ".join(wrong) + " Correct it and submit again."
            elif name in ("look_at", "upstream_of", "find_outside"):
                out = getattr(desk, name)(**args)
                used += 1
            else:
                raise ValueError(f"there is no tool called {name}")
        except (ValueError, TypeError, KeyError, AttributeError) as e:         # wrong arguments go back to the model as text
            out, step["problem"] = f"Error: {e}", str(e)
            used += 1
        steps.append(step)
        talk += [{"role": "assistant", "content": thought, "tool_calls": [{"id": c.get("id") or f"call{len(steps)}", "type": "function", "function": c["function"]}]},
                 {"role": "tool", "tool_call_id": c.get("id") or f"call{len(steps)}", "content": out if isinstance(out, str) else json.dumps(out)}]
    final = [next((s["add"] for s in result["swaps"] if s["remove"] == c), c) for c in desk.listed]
    return result | {"list": final, "steps": steps, "tokens": tokens, "looks": used}
