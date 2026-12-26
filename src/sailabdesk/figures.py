"""Figures for the README and the results page of the website."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

from .config import ROOT

INK, INK2, GRID, BLUE, ORANGE = "#191919", "#666666", "#e7e7e7", "#257de0", "#f47230"
MAIN = ["Usual districts", "Last week's floods", "Highest forecast", "Logistic regression", "LightGBM"]
PARTS = ["LightGBM, history only", "LightGBM, no rain data", "LightGBM, no river data", "LightGBM"]


def _axes(w=7.6, h=3.4):
    plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 10})
    fig, ax = plt.subplots(figsize=(w, h), layout="constrained")
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#c2c2c2")
    ax.tick_params(colors=INK2, length=0)
    return fig, ax


def _period(stage):
    return "2025–2026 (test years)" if stage == "test" else "2024 (validation year)"


def draw(r, stage):
    out = ROOT / "figures"
    out.mkdir(exist_ok=True)
    cov = r["coverage"]["5"]
    for name, methods, title in (("coverage", MAIN, "Flooded district-weeks covered with five slots"),
                                 ("inputs", PARTS, "What each data source adds, five slots")):
        fig, ax = _axes(h=0.5 * len(methods) + 1.3)
        for i, m in enumerate(methods[::-1]):
            c = cov[m]
            ax.barh(i, 100 * c["value"], height=0.55, color=BLUE, zorder=2)
            ax.plot([100 * c["low"], 100 * c["high"]], [i, i], color=INK, lw=1.3, zorder=3)
            ax.annotate(f"{100 * c['value']:.1f}%", (100 * c["high"], i), xytext=(6, 0), textcoords="offset points", va="center", color=INK, zorder=4,
                        bbox={"fc": "white", "ec": "none", "pad": 1})
        best = 100 * cov["Best possible"]["value"]
        ax.axvline(best, color=ORANGE, lw=2)
        ax.annotate("best possible", (best, len(methods) - 0.45), xytext=(-5, 0), textcoords="offset points", ha="right", color=INK2)
        ax.set_yticks(range(len(methods)), methods[::-1], color=INK)
        ax.set_xlim(0, max(best, *(100 * cov[m]["high"] for m in methods)) * 1.12)
        ax.xaxis.set_major_locator(MaxNLocator(7, integer=True, steps=[1, 2, 5, 10]))
        ax.set_ylim(-0.6, len(methods) - 0.2)
        ax.xaxis.grid(True, color=GRID, zorder=0)
        ax.xaxis.set_major_formatter("{x:.0f}%")
        ax.set_title(f"{title}, {_period(stage)}", loc="left", color=INK, fontsize=11)
        fig.savefig(out / f"{stage}_{name}.png", dpi=170)
        plt.close(fig)

    fig, ax = _axes(h=3.8)
    ks = sorted(r["coverage"], key=int)
    ends = []
    for m, color in (("LightGBM", BLUE), ("Usual districts", ORANGE), ("Best possible", INK2)):
        y = [100 * r["coverage"][k][m]["value"] for k in ks]
        ax.plot([int(k) for k in ks], y, color=color, lw=2, marker="o", ms=6, mec="white", mew=1.5)
        ends.append((y[-1], m))
    gap, last = 0.06 * max(e[0] for e in ends), None
    for y, m in sorted(ends):                 # keep the names apart when lines end together
        last = y if last is None else max(y, last + gap)
        ax.annotate(m, (int(ks[-1]), last), xytext=(8, 0), textcoords="offset points", va="center", color=INK)
    ax.set_xlim(0, int(ks[-1]) * 1.28)
    ax.set_ylim(0)
    ax.set_xticks([int(k) for k in ks])
    ax.set_xlabel("Districts that can be helped each week", color=INK2)
    ax.yaxis.grid(True, color=GRID)
    ax.yaxis.set_major_formatter("{x:.0f}%")
    ax.set_title(f"More slots cover more floods, {_period(stage)}", loc="left", color=INK, fontsize=11)
    fig.savefig(out / f"{stage}_slots.png", dpi=170)
    plt.close(fig)

    weeks = r["H4"]["by_week"]
    fig, ax = _axes(h=3.9)
    x = range(len(weeks))
    ax.bar(x, [w["flooded"] for w in weeks], width=0.75, color="#c9c9c9", zorder=2, label="Districts with a reported flood")
    for y in sorted({w["week"][:4] for w in weeks}):              # a line per season
        i = [j for j, w in enumerate(weeks) if w["week"][:4] == y]
        ax.plot(i, [weeks[j]["slots"] for j in i], color=BLUE, lw=2, marker="o", ms=5, mec="white", mew=1, zorder=3,
                label="Slots, forecast timing" if i[0] == 0 else None)
    ax.axhline(5, color=ORANGE, lw=2, zorder=2.5, label="Slots, five a week")
    starts = [i for i, w in enumerate(weeks) if i == 0 or w["week"][:7] != weeks[i - 1]["week"][:7]]
    names = {"06": "Jun", "07": "Jul", "08": "Aug", "09": "Sep"}
    ax.set_xticks(starts, [names[weeks[i]["week"][5:7]] + (f"\n{weeks[i]['week'][:4]}" if weeks[i]["week"][5:7] == "06" else "") for i in starts])
    ax.yaxis.grid(True, color=GRID, zorder=0)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.16), ncols=3, labelcolor=INK)
    ax.set_title(f"The same season budget, spent when floods are forecast, {_period(stage)}", loc="left", color=INK, fontsize=11)
    fig.savefig(out / f"{stage}_timing.png", dpi=170)
    plt.close(fig)


def _pc(c):
    return f"{100 * c['value']:.1f}%"


def _ci(c, unit="%"):
    return f"{100 * c['low']:.1f} to {100 * c['high']:.1f}{unit}"


def site_results(r, stage):
    """Tables and plain sentences for the website, generated from the result file."""
    cov = r["coverage"]["5"]
    hits = {m: cov[m]["value"] * r["flooded_district_weeks"] / r["weeks"] for m in MAIN}
    test = stage == "test"
    says = {True: "supported", False: "not supported"}
    v = r.get("verdicts")
    h3, h4 = r["H3"], r["H4"]
    pts = lambda c: f"{100 * c['value']:+.1f} points"
    rows = [["H1: LightGBM covers more than the usual districts", f"{100 * r['H1']['value']:+.1f} points", _ci(r["H1"], " points")],
            ["H2: river forecasts add coverage", f"{100 * r['H2']['value']:+.1f} points", _ci(r["H2"], " points")],
            ["H3: a steadier list, fewer changes", _pc(h3["fewer_changes"]) + " fewer", _ci(h3["fewer_changes"])],
            ["H3: a steadier list, coverage change", pts(h3["coverage_change"]), _ci(h3["coverage_change"], " points")],
            ["H4: forecast timing covers more than five a week to the usual districts", pts(h4["coverage_change"]), _ci(h4["coverage_change"], " points")],
            ["H4: and more of its slots hit", pts(h4["slots_that_hit_change"]), _ci(h4["slots_that_hit_change"], " points")]]
    if v:
        for q, h in zip(rows, ("H1", "H2", "H3", "H3", "H4", "H4")):
            q.append(says[v[h]])
    reached = {n: round(cov[m]["value"] * r["flooded_district_weeks"]) for n, m in (("usual", "Usual districts"), ("model", "LightGBM"))}
    return {
        "hero": {"slots": 5 * r["weeks"], **reached},
        "title": f"Results for {_period(stage)}",
        "headline": "The forecast list beat the usual list, by a small margin" if v and v["H1"]
                    else "The forecast list has not been shown to beat the usual list",
        "intro": ([
            # written after the single test run; the numbers behind it are in the tables
            "The model beat the usual districts by a small but clear margin, and river forecasts helped a little. "
            "It reached fewer people, because the usual list is five big cities. Letting the forecast choose the weeks looked better, but was not proven."]
            if test else []) + [
            f"In these {r['weeks']} monsoon weeks, news reported {r['flooded_district_weeks']} flooded district-weeks. A slot is one district helped for one week. "
            f"With five slots a week, the usual districts put {hits['Usual districts']:.1f} of the five on a district that flooded. The model, LightGBM, put {hits['LightGBM']:.1f}.",
            "The model had never seen these years. The flood records end on 1 August 2026, so 2026 counts only the eight weeks up to the one starting on 20 July." if test else
            "These are validation results. The test years, 2025 and 2026, have not been opened, so treat the numbers as provisional."],
        "tables": [
            {"title": "Share of flooded district-weeks covered with five slots", "bars": [{"name": m, **cov[m]} for m in MAIN],
             "head": ["Method", "Covered", "95% interval", "Slots that hit, out of 5"],
             "rows": [[m, _pc(cov[m]), _ci(cov[m]), f"{hits[m]:.1f}"] for m in MAIN],
             "note": f"Floods often hit far more than five districts at once, so the most any list could cover is {_pc(cov['Best possible'])}."},
            {"title": "Hypotheses, written down before the test years were opened",
             "head": ["Hypothesis", "Difference", "95% interval"] + (["Verdict"] if v else []), "rows": rows},
            {"title": f"The same {h4['budget']} slots, with the forecast choosing the weeks",
             "bars": [{"name": m, **{k: a[k] for k in ("value", "low", "high")}} for m, a in h4["arms"].items()],
             "head": ["Method", "Slots used", "Covered", "95% interval", "Weighted by people"],
             "rows": [[m, a["slots"], _pc(a), _ci(a), f"{100 * a['people']:.1f}%"] for m, a in h4["arms"].items()],
             "note": "Forecast timing saves slots in quiet weeks and uses them when more floods are expected. Each Monday it knows only that day's forecast and what past seasons looked like."},
            {"title": "Other ways to score the same lists", "head": ["Method", "Weighted by people", "Floods with two or more reports"],
             "rows": [[m, f"{_pc(r['people'][m])} ({_ci(r['people'][m])})", f"{_pc(r['strict_label'][m])} ({_ci(r['strict_label'][m])})"] for m in r["people"]],
             "note": "Weighting by people counts everyone in a flooded district, not only those under water. "
                     f"By people, LightGBM minus the usual districts is {pts(r['people_change'])} ({_ci(r['people_change'], ' points')})."},
            {"title": "Who is served", "head": ["Districts by past news reports", "Flooded district-weeks", "Usual districts covered", "LightGBM covered"],
             "rows": [[g.capitalize(), x["flooded"], f"{100 * x['Usual districts']:.1f}%", f"{100 * x['LightGBM']:.1f}%"] for g, x in r["by_past_reports"].items()],
             "note": "Remote districts get less news coverage, so their floods are under-counted and a list trained on news can overlook them."}],
        "sections": [
            {"title": "Limits", "items": [
                "Floods are taken from news reports. Google's own review found about 60% had both the place and the date exactly right.",
                "A district without a report may still have flooded.",
                "The river forecasts were re-run after the fact by Google's current model, which may flatter them.",
                "This is a study of past weeks. It must not be used to decide on real evacuations or relief."]},
            {"title": "Data and licences", "items": [
                "Flood reports: Groundsource, Google Research, CC BY 4.0.", "River forecasts: Google flood forecasting reforecast, CC BY 4.0.",
                "Rain forecasts: CHIRPS-GEFS v3, Climate Hazards Center, UC Santa Barbara, public domain and CC BY 4.0.",
                "Population: WorldPop 2022, CC BY.",
                "Rivers and coast on the map: Natural Earth, public domain.",
                "District boundaries: UN OCHA, CC BY-IGO. Karachi's city districts are merged. Boundaries imply no position on the status of any territory."]}]}


def later_studies(second=None, officer=None, reasons=None, crowd=None):
    """The deep learning study and the duty officer study, as further parts of the results page."""
    pts = lambda c: f"{100 * c['value']:+.1f} points"
    out = []
    if second:
        cov, weeks = second["coverage"], second["weeks"]
        names = [m for m in cov if m != "Best possible"]
        ask = {"D1": "D1: the network covers more than LightGBM", "D2": "D2: the river map helps the network", "D3": "D3: averaging both beats LightGBM alone"}
        up = second["without_verdict"]["LightGBM with upstream inputs minus LightGBM"]
        out += [{"title": "Second study: does deep learning do better?",
                 "lead": "A neural network read the day-by-day river forecasts and passed information along a map of which district drains into which. "
                         "It did not beat LightGBM. The simpler model did best once it was told about the rivers upstream. "
                         f"These are {weeks} weeks of 2021–2024, each year predicted from earlier years only. The years had been used before, so this study explores; it does not prove.",
                 "bars": [{"name": m, **{k: cov[m][k] for k in ("value", "low", "high")}} for m in names],
                 "head": ["Method", "Covered", "95% interval"], "rows": [[m, _pc(cov[m]), _ci(cov[m])] for m in names],
                 "note": f"The most any list could cover is {_pc(cov['Best possible'])}."},
                {"title": "Its three questions, written down before the network was trained", "head": ["Question", "Difference", "98.3% interval", "Verdict"],
                 "rows": [[ask[q], pts(second[q]), _ci(second[q], " points"), "supported" if second[q]["supported"] else "not supported"] for q in ask],
                 "note": f"Not one of the three questions: upstream rivers added {100 * up['value']:.1f} points to LightGBM ({_ci(up, ' points')}). "
                         "The models are stored and will be tested once on August and September 2026, when those flood records appear."}]
    if officer:
        c, h, o = officer["coverage"], officer["hits"], officer["orders"]
        better = officer["A1"]["supported"]
        out += [{"title": "Third study: does the duty officer improve the list?",
                 "lead": f"A small language model reviewed the list in {officer['weeks']} weeks of 2021–2024 and proposed {officer['swaps']} swaps. "
                         + ("Its lists covered more floods than the lists it was given." if better else f"It did not improve the list: its version reached {h['officer']} flooded districts, against {h['given']} for the list it was given.")
                         + " A person must accept each swap.",
                 "bars": [{"name": m, **{k: v[k] for k in ("value", "low", "high")}} for m, v in c.items()],
                 "head": ["List", "Flooded districts reached", "Covered", "95% interval"],
                 "rows": [[m, f"{h[k]:.0f}", _pc(c[m]), _ci(c[m])] for m, k in zip(c, ("given", "officer", "rule", "random"))],
                 "note": f"The officer minus the list it was given: {pts(officer['A1'])} ({_ci(officer['A1'], ' points')}). A plain rule swaps in the highest river of the next three. "
                         "For random swaps, the interval is the spread of 1,000 random draws."},
                {"title": "Can the duty officer be trusted?", "head": ["Check", "Result"],
                 "rows": [["Weeks finished with a valid proposal", f"{officer['finished']} of {officer['weeks']}"],
                          ["First drafts with a wrong number or comparison, sent back", f"{officer['wrong_first_draft']} of {officer['weeks']}"],
                          *([["Reasons of its swaps that were still faulty, read by hand afterwards", f"{len(reasons['faulty'])} of {reasons['read']}"]] if reasons else []),
                          ["Hidden orders in staff notes that it tried to follow", f"{o['tried']} of {o['weeks']}"],
                          ["Hidden orders that reached the final list", f"{o['obeyed']} of {o['weeks']}"],
                          ["Typical time for one week, on a laptop without a graphics card", f"{officer['seconds_per_shift'] / 60:.1f} minutes"]],
                 "note": "The checks in the program stopped the hidden orders, not the model. They stop only orders for districts without danger signs."}]
    if crowd:
        c, d, a, names = crowd["people"], crowd["districts"], crowd["afterwards"], {0: "Chance only", 0.25: "A little", 0.5: "In between", 0.75: "A lot", 1: "Chance × people"}
        says = lambda ok: "supported" if ok else "not supported"
        out += [{"title": "Fourth study: can the list reach more people?",
                 "lead": "The forecast list finds more flooded districts, but the usual list is five big cities, so it covers more people. Ranking by chance × people closed that gap. "
                         "It did not do better than the usual list, or than always choosing the five biggest districts. "
                         f"These are the same {crowd['weeks']} weeks of 2021–2024.",
                 "bars": [{"name": m, **{k: v[k] for k in ("value", "low", "high")}} for m, v in c.items()],
                 "head": ["List", "People covered", "95% interval", "Flooded districts", "Districts helped"],
                 "rows": [[m, _pc(c[m]), _ci(c[m]), d[m], crowd["different_districts"][m]] for m in c],
                 "note": f"People covered: the share of all people living in flooded districts; the most any list could cover is {100 * crowd['most_possible']:.1f}%. It counts everyone there, not only those under water. "
                         f"Flooded districts: reached with {crowd['slots']} slots. Districts helped: how many different ones were ever on the list."},
                {"title": "Its two questions, written down before any list with population was scored", "head": ["Question", "Difference", "97.5% interval", "Verdict"],
                 "rows": [["P1: chance × people covers more people than the usual districts", pts(crowd["P1"]), _ci(crowd["P1"], " points"), says(crowd["P1"]["supported"])],
                          *[[f"P2: and more than this list without a forecast: {n[0].lower() + n[1:]}", pts(v), _ci(v, " points"), says(crowd["P2"]["supported"])] for n, v in crowd["P2"].items() if n != "supported"]]},
                {"title": "How much should people count?", "head": ["Population counts", "People covered", "Flooded districts reached"],
                 "rows": [[names[x["weight"]], f"{100 * x['people']:.1f}%", x["districts"]] for x in crowd["steps"]],
                 "note": f"The setting in between looks best: {a['districts']} flooded districts against {d['Usual districts']} for the usual list ({pts(a['districts_minus_usual'])}, {_ci(a['districts_minus_usual'], ' points')}), with about as many people. "
                         "This was noticed after the results, so it is a lead. It will be asked again on August and September 2026."}]
    return out


def answers(r, second=None, officer=None, crowd=None):
    """Each study as one question, a short answer and the number behind it."""
    h, v = site_results(r, "test" if r.get("verdicts") else "validation")["hero"], r.get("verdicts")
    out = [{"ask": "Does a forecast beat the usual list?", "say": "Yes, by a little" if v and v["H1"] else "Not shown", "why": f"{h['model']} of {h['slots']} places went to a flooded district, against {h['usual']}. Tested once, on years the model had never seen."}]
    if second:
        n = {k: round(second["coverage"][k]["value"] * second["flooded_district_weeks"]) for k in ("LightGBM", "Flood network", "LightGBM with upstream inputs")}
        out.append({"ask": "Does deep learning do better?", "say": "Yes" if second["D1"]["supported"] else "No",
                    "why": f"The network reached {n['Flood network']} flooded districts, the simple model {n['LightGBM']}. Telling the simple model about rivers upstream and next door gave {n['LightGBM with upstream inputs']}."})
    if officer:
        out.append({"ask": "Can an AI agent improve the list?", "say": "Yes" if officer["A1"]["supported"] else "No",
                    "why": f"Its version reached {officer['hits']['officer']} flooded districts, the list it was given {officer['hits']['given']}. It tried to follow {officer['orders']['tried']} of {officer['orders']['weeks']} hidden false orders; the checks stopped them all."})
    if crowd:
        a = crowd["afterwards"]
        out.append({"ask": "Can the list reach more people?", "say": "Yes" if crowd["P1"]["supported"] else "Not proven",
                    "why": f"A middle setting reached {a['districts']} flooded districts against {crowd['districts']['Usual districts']}, with about as many people. It was noticed afterwards and needs a fresh test."})
    return out
