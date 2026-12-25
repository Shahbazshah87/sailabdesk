"use strict";
const $ = (s) => document.querySelector(s);
const SVG = "http://www.w3.org/2000/svg";
const LEVELS = [[0.02, "--q0", "under 2%"], [0.05, "--q1", "2–5%"], [0.15, "--q2", "5–15%"], [0.3, "--q3", "15–30%"], [2, "--q4", "30% or more"]];
let site, rows = [], byId = {}, log = [], year = "";
const names = {}, provinces = {}, english = {};
let chosen = null, server = true, loadNo = 0;

// English is the key; Urdu comes from ur.js. {name} parts are filled in afterwards.
let lang = "en";
const T = (text, v = {}) => ((lang === "ur" && UR[text]) || text).replace(/\{(\w+)\}/g, (_, k) => v[k]);

// All text goes in through textContent, never as HTML.
function el(tag, attrs = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (v === true) n.setAttribute(k, "");
    else if (v !== false && v != null) n.setAttribute(k, v);
  }
  n.append(...kids.filter((x) => x != null));
  return n;
}
function svg(tag, attrs = {}, text) {
  const n = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (text != null) n.textContent = text;
  return n;
}
// The eight-pointed ajrak star marks ranks, hits and slots.
const STAR = "M0-13 3.9-9.2H9.2V-3.9L13 0 9.2 3.9V9.2H3.9L0 13-3.9 9.2H-9.2V3.9L-13 0-9.2-3.9V-9.2H-3.9z";
function star(on, text) {
  const size = text == null ? 18 : 38, s = svg("svg", { viewBox: "-14 -14 28 28", width: size, height: size, class: on ? "star on" : "star", "aria-hidden": "true" });
  s.append(svg("path", { d: STAR }));
  if (text != null) s.append(svg("text", { y: 4.4 }, text));
  return s;
}
// Keeps "96%" and "2–5%" in reading order inside right-to-left text.
const ltr = (t) => (lang === "ur" && /^[\d.–%]+$/.test(t) ? `\u2066${t}\u2069` : t);
const pct = (p) => ltr((p < 0.01 ? T("under 1%") : Math.round(p * 100) + "%"));
const num = (v) => (v == null ? T("no data") : v.toLocaleString("en", { maximumFractionDigits: 1 }));
const mm = (v) => (v == null ? T("no data") : T("{v} mm", { v: num(v) }));
const nice = (iso) => new Date(iso + "T00:00").toLocaleDateString(lang === "ur" ? "ur-PK-u-nu-latn" : "en-GB", { day: "numeric", month: "long", year: "numeric" });
const colour = (p) => `var(${LEVELS.find((l) => p < l[0])[1]})`;
const slots = () => Math.min(30, Math.max(1, Math.round(+$("#slots").value) || site.slots));
const ranked = () => [...rows].sort((a, b) => b.p - a.p || (a.id < b.id ? -1 : 1));

function tip(e, ...lines) {
  const t = $("#tip");
  t.replaceChildren(el("b", {}, lines[0]), ...lines.slice(1).filter(Boolean).map((l) => el("div", { class: "muted" }, l)));
  t.hidden = false;
  const r = t.getBoundingClientRect();
  const at = e.clientX == null || e.type === "focus" ? e.target.getBoundingClientRect() : { left: e.clientX, top: e.clientY };
  t.style.left = Math.max(4, Math.min(at.left + 14, innerWidth - r.width - 8)) + "px";
  t.style.top = Math.max(4, Math.min(at.top + 14, innerHeight - r.height - 8)) + "px";
}
const untip = () => { $("#tip").hidden = true; };

// ------------------------------------------------------------------ decisions
const local = {
  read: () => JSON.parse(localStorage.getItem("sailabdesk") || "[]"),
  add(d) { const all = this.read(); all.unshift({ id: Date.now(), time: new Date().toLocaleString("sv").slice(0, 19), ...d }); localStorage.setItem("sailabdesk", JSON.stringify(all)); },
};
async function getDecisions() {
  if (server && !site.static) {
    try { const r = await fetch("api/decisions"); if (r.ok) return r.json(); } catch { /* no server */ }
  }
  server = false;
  return local.read();
}
async function save(d) {
  if (!server) { local.add(d); log = local.read(); return; }
  const r = await fetch("api/decisions", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(d) });
  if (!r.ok) throw new Error(T("The decision was not saved. Check the replacement and reason, then try again."));
  log = await getDecisions();
}

// ----------------------------------------------------------------------- desk
async function loadWeek() {
  const mine = ++loadNo, week = $("#week").value;
  $("#map").style.opacity = 0.5;
  const r = await fetch(`data/week-${week}.json`);
  if (mine !== loadNo) return;                       // a newer choice was made meanwhile
  if (!r.ok) { $("#summary").textContent = T("This week could not be loaded. Restart the website and try again."); return; }
  rows = await r.json();
  rows.forEach((x) => { x.province = provinces[x.id]; });
  byId = Object.fromEntries(rows.map((x) => [x.id, x]));
  $("#map").style.opacity = 1;
  $("#prev").disabled = $("#week").selectedIndex === 0;
  $("#next").disabled = $("#week").selectedIndex === $("#week").options.length - 1;
  draw();
}

// The headline is a sentence with two controls inside it.
const stepper = document.querySelector(".stepper"), weekBox = $("#week");
function ask() {
  const bits = T("Help {k} districts in the week after {d}", { k: "\u0001", d: "\u0002" }).split(/([\u0001\u0002])/);
  $("#ask").replaceChildren(...bits.map((b) => (b === "\u0001" ? stepper : b === "\u0002" ? weekBox : b)));
}

function draw() {
  const k = slots(), top = ranked().slice(0, k), pick = new Set(top.map((x) => x.id)), show = $("#reveal").checked;
  document.querySelectorAll("#map path[id]").forEach((p) => { p.style.fill = colour(byId[p.id].p); });
  const centre = (id) => { const b = document.getElementById(id).getBBox(); return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; };
  const marks = show ? rows.filter((x) => x.reports && !pick.has(x.id)).map((x) => {
    const c = centre(x.id);
    return svg("circle", { cx: c.x, cy: c.y, r: 8, class: "flood" });
  }) : [];
  const at = apart(top.map((x) => centre(x.id)), 40);
  at.forEach((c) => { if (Math.hypot(c.x - c.x0, c.y - c.y0) > 6) marks.push(svg("line", { x1: c.x0, y1: c.y0, x2: c.x, y2: c.y, class: "lead" })); });
  at.forEach((c, i) => {
    const g = svg("g", { transform: `translate(${c.x} ${c.y})` });
    g.append(svg("path", { d: STAR, transform: "scale(1.5)", class: show && top[i].reports ? "rank hit" : "rank", "vector-effect": "non-scaling-stroke" }), svg("text", { y: 6.5, "text-anchor": "middle" }, i + 1));
    marks.push(g);
  });
  $("#dots").replaceChildren(...marks);
  $("#dotkey").hidden = $("#redkey").hidden = !show;
  outcome(top, k, show);
  const w = site.weeks.find((x) => x.week === weekBox.value), use = Math.min(30, w.planned);
  $("#plan").replaceChildren(T("Forecast timing: use {n} of the season's {b} slots this week.", { n: w.planned, b: w.budget }), ...(use > 0 && use !== k
    ? [el("button", { type: "button", onclick: () => { $("#slots").value = use; draw(); } }, T("Use {n}", { n: use }))] : []));
  $("#less").disabled = k <= 1;
  $("#more").disabled = k >= 30;
  $("#list").replaceChildren(...top.map((x, i) => item(x, i)));
  $("#list").classList.toggle("long", k > 6);
  ribbon();
  table();
  district(chosen || top[0].id, false);
}

// Push neighbouring marks apart so every rank stays readable.
function apart(points, gap) {
  const a = points.map((c) => ({ ...c, x0: c.x, y0: c.y }));
  for (let n = 0; n < 80; n++) {
    a.forEach((p, i) => a.slice(i + 1).forEach((q) => {
      const dx = q.x - p.x || 0.1, dy = q.y - p.y || 0.1, d = Math.hypot(dx, dy);
      if (d < gap) { const m = (gap - d) / 2 / d; p.x -= dx * m; p.y -= dy * m; q.x += dx * m; q.y += dy * m; }
    }));
  }
  return a;
}

function outcome(top, k, show) {
  const flooded = rows.filter((x) => x.reports), line = (label, list) => {
    const hits = list.filter((x) => x.reports).length;
    return el("div", {}, el("b", {}, label), el("span", {}, ...list.map((_, i) => star(i < hits))), el("b", {}, T("{h} of {k}", { h: hits, k: list.length })));
  };
  $("#score").replaceChildren(...(show && flooded.length ? [line(T("This list"), top), k === site.slots ? line(T("Usual {k}", { k }), rows.filter((x) => x.usual)) : ""] : []));
  $("#summary").textContent = !show ? T("Decide first, then switch on what was reported afterwards.")
    : flooded.length ? T("News reported floods in {f} districts.", { f: flooded.length }) : T("No floods were reported that week.");
}

// ---------------------------------------------------------- the season as a river
function ribbon() {
  const box = $("#river"), W = box.clientWidth;
  if (!W || !rows.length) return;
  const show = $("#reveal").checked, weeks = site.weeks.filter((w) => w.week.startsWith(year)), total = weeks.reduce((a, w) => a + w.flooded, 0) || 1;
  const up = weeks.map((w) => w.planned / w.budget), down = weeks.map((w) => w.flooded / total), max = Math.max(...up, ...down);
  const pad = 20, gap = (W - 2 * pad) / 17, X = (i) => pad + i * gap, MID = 76, S = (v) => 52 * v / max, H = show ? 186 : 104;
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, style: `height:${H}px`, role: "img", "aria-label": T("The season, week by week") });
  const bank = (vals, y0, way) => {               // smooth, and never past the weekly values
    const full = weeks.length > 16, p = [[0, vals[0]], ...vals.map((v, i) => [X(i), v]), ...(full ? [[W, vals[vals.length - 1]]] : [[X(vals.length - 1) + gap / 2, 0]])].map(([x, v]) => [x, y0 + way * S(v)]);
    return `M${p[0][0]} ${y0}L${p[0][0]} ${p[0][1]}` + p.slice(1).map(([x, y], i) => { const m = (p[i][0] + x) / 2; return `C${m} ${p[i][1]} ${m} ${y} ${x} ${y}`; }).join("") + `V${y0}Z`;
  };
  s.append(svg("rect", { x: 0, y: MID, width: weeks.length > 16 ? W : X(weeks.length - 0.5), height: 4, fill: "var(--q2)" }), svg("path", { d: bank(up, MID, -1), fill: "var(--q2)" }));
  if (show) s.append(svg("path", { d: bank(down, MID + 6, 1), fill: "var(--madder)" }));
  let month = "";
  weeks.forEach((w, i) => {
    const d = new Date(w.week + "T00:00"), m = d.toLocaleDateString(lang === "ur" ? "ur-PK" : "en-GB", { month: "long" });
    if (m !== month && i < weeks.length - 1) s.append(svg("text", { x: X(i), y: H - 4, "text-anchor": i ? "middle" : "start" }, m));
    month = m;
  });
  if (weeks.length < 17) s.append(svg("text", { x: X(weeks.length) + 6, y: MID + 4 }, T("Flood records end here")));
  const i = weeks.findIndex((w) => w.week === weekBox.value), now = weeks[i];
  if (now) {
    const end = i > weeks.length / 2 && weeks.length > 16, x = X(i) + (end ? -10 : 10), anchor = end ? "end" : "start";
    s.append(svg("line", { x1: X(i), x2: X(i), y1: 4, y2: show ? 146 : MID + 4, stroke: "var(--white)", "stroke-width": 2 }),
      svg("text", { x, y: 16, "text-anchor": anchor, class: "now" }, T("{n} suggested", { n: now.planned })));
    if (show) s.append(svg("text", { x, y: 152, "text-anchor": anchor, class: "now" }, T("{n} flooded", { n: now.flooded })));
    s.append(svg("path", { d: STAR, transform: `translate(${X(i)} ${MID + 2}) scale(.8)`, fill: "var(--white)" }));
  }
  weeks.forEach((w, j) => {
    const hot = svg("rect", { x: X(j) - gap / 2, y: 0, width: gap, height: H, class: "hot" });
    hot.addEventListener("pointermove", (e) => tip(e, nice(w.week), T("{n} suggested", { n: w.planned }), show && T("{n} flooded", { n: w.flooded })));
    hot.addEventListener("pointerleave", untip);
    hot.addEventListener("click", () => { weekBox.value = w.week; loadWeek(); });
    s.append(hot);
  });
  box.replaceChildren(s);
}

function item(x, i) {
  const li = el("li"), msg = el("p", { class: "muted", role: "status", hidden: true });
  const say = (text, bad) => { msg.textContent = text; msg.className = bad ? "error" : "muted"; msg.hidden = false; };
  const base = () => ({ week: $("#week").value, slots: slots(), district: x.id });
  const options = ranked().slice(slots()).sort((a, b) => names[a.id].localeCompare(names[b.id])).map((o) => el("option", { value: o.id }, names[o.id]));
  const other = el("select", {}, el("option", { value: "" }, T("Choose a district")), ...options);
  const why = el("input", { type: "text", maxlength: 500, placeholder: T("For example: relief already in place") });
  const form = el("form", { class: "override", hidden: true, onsubmit: async (e) => {
    e.preventDefault();
    if (!other.value || !why.value.trim()) return say(T("Choose a district and write a reason."), true);
    try {
      await save({ ...base(), action: "override", replacement: other.value, reason: why.value.trim() });
      form.hidden = true; mark("override"); say(T("Replaced with {d}. Saved to the log.", { d: names[other.value] }));
    } catch (err) { say(err.message, true); }
  } }, el("label", {}, T("Send help here instead"), other), el("label", {}, T("Reason"), why), el("div", {}, el("button", { class: "primary" }, T("Save override"))));
  const done = log.find((d) => d.week === weekBox.value && d.district === x.id), show = $("#reveal").checked;
  const yes = el("button", { type: "button", onclick: async () => {
    try { await save({ ...base(), action: "accept", reason: "" }); form.hidden = true; mark("accept"); say(T("Accepted. Saved to the log.")); } catch (err) { say(err.message, true); }
  } }, T("Accept"));
  const swap = el("button", { type: "button", onclick: () => { form.hidden = !form.hidden; } }, T("Override"));
  const mark = (a) => { yes.setAttribute("aria-pressed", a === "accept"); swap.setAttribute("aria-pressed", a === "override"); };
  mark(done && done.action);
  if (done) say(done.action === "accept" ? T("Accepted. Saved to the log.") : T("Replaced with {d}. Saved to the log.", { d: names[done.replacement] }));
  li.append(star(show && x.reports, i + 1),
    el("div", { class: "row" }, el("button", { class: "link", type: "button", onclick: () => district(x.id, true) }, names[x.id]), el("span", { class: "big" }, pct(x.p))),
    el("div", {},
      el("div", { class: "actions" }, el("p", { class: "muted" }, T((x.why.find((w) => w[1] > 0) || ["No single strong reason"])[0])), yes, swap), form, msg));
  const path = document.getElementById(x.id);
  li.addEventListener("pointerenter", () => path.classList.add("hot"));
  li.addEventListener("pointerleave", () => path.classList.remove("hot"));
  return li;
}

function table() {
  const show = $("#reveal").checked, find = $("#find").value.trim().toLowerCase();
  const list = ranked().map((x, i) => [x, i + 1]).filter(([x]) => [names[x.id], english[x.id], x.province].some((t) => t.toLowerCase().includes(find)));
  $("#table").replaceChildren(
    el("thead", {}, el("tr", {}, el("th", { class: "n" }, T("Rank")), el("th", {}, T("District")), el("th", {}, T("Province")), el("th", { class: "n" }, T("Chance")), el("th", { class: "n" }, T("Rain, 5 days (mm)")),
      el("th", { class: "n" }, T("River against flood level")), show ? el("th", { class: "n" }, T("Flood reports")) : null)),
    el("tbody", {}, ...list.map(([x, n]) => el("tr", {}, el("td", { class: "n" }, String(n)), el("td", {}, el("button", { class: "link", type: "button", onclick: () => district(x.id, true) }, names[x.id])), el("td", {}, x.province), el("td", { class: "n" }, pct(x.p)), el("td", { class: "n" }, num(x.rain5)),
      el("td", { class: "n" }, x.river ? Math.round(100 * Math.max(...x.river.flow.filter((f) => f != null)) / x.river.flood) + "%" : T("no data")), show ? el("td", { class: "n" }, String(x.reports)) : null))));
}

// ------------------------------------------------------------- district detail
function district(id, jump) {
  if (jump) chosen = id;
  const x = byId[id], box = $("#district"), rank = ranked().findIndex((r) => r.id === id) + 1;
  const biggest = Math.max(...x.why.map((w) => Math.abs(w[1])), 0.01), fact = ([v, t], i) => el("div", { class: i ? "" : "lead" }, el("dt", {}, t), el("dd", {}, v));
  box.replaceChildren(
    el("h2", {}, T("Why {d} ranks {r} of {n}", { d: names[id], r: rank, n: rows.length })),
    el("dl", { class: "facts" }, ...[
      [pct(x.p), T("estimated chance of a reported flood in the next {h} days", { h: site.horizon })],
      [mm(x.rain5), T("Rain forecast, 5 days")], [x.rain5x == null ? T("no data") : T("{v} times", { v: num(x.rain5x) }), T("5-day rain against normal")],
      [mm(x.rain10), T("Rain forecast, 10 days")], [num(x.past), T("Flooded weeks per year, so far")], [T(x.last ? "Yes" : "No"), T("Flood reported last week")],
    ].map(fact)),
    el("div", { class: "grid3" },
      el("div", {}, el("h3", {}, T("What moved this score")), ...x.why.flatMap(([t, v]) => [
        el("div", { class: "reason" }, el("span", {}, T(t)), el("span", {}, T(v > 0 ? "raises" : "lowers"))),
        el("div", { class: "push", "aria-hidden": "true" }, el("i", { class: v > 0 ? "up" : "down", style: `width:${Math.max(3, 100 * Math.abs(v) / biggest)}%` }))])),
      el("div", {}, el("h3", {}, T("River forecast at the largest river point")), x.river ? river(x.river) : el("p", { class: "muted" }, T("No river point in this district."))),
      whatif(id)));
  if (jump) box.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
}

function river(r) {
  const W = 420, H = 220, L = 58, R = 104, TOP = 14, B = 34, vals = r.flow.filter((v) => v != null);
  const max = Math.max(...vals, r.flood) * 1.12, last = r.lead[r.lead.length - 1];
  const X = (d) => L + (W - L - R) * d / last, Y = (v) => H - B - (H - TOP - B) * v / max;
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img",
    "aria-label": T("Forecast river flow peaks at {a} cubic metres per second; the usual flood level is {b}.", { a: num(Math.max(...vals)), b: num(r.flood) }) });
  const rough = max / 3.5, unit = 10 ** Math.floor(Math.log10(rough)), step = [1, 2, 5, 10].find((m) => m * unit >= rough) * unit;
  for (let v = 0; v <= max; v += step) {
    s.append(svg("line", { x1: L, x2: W - R, y1: Y(v), y2: Y(v), stroke: "var(--grid)" }), svg("text", { x: L - 6, y: Y(v) + 4, "text-anchor": "end" }, (+v.toPrecision(6)).toLocaleString("en")));
  }
  [0, 5, last].forEach((d) => s.append(svg("text", { x: X(d), y: H - 14, "text-anchor": "middle" }, d === 0 ? T("today") : T("day {d}", { d }))));
  for (const [v, t] of [[r.flood, "2-year flood"], [r.severe, "20-year flood"]]) {
    if (v > max) continue;
    s.append(svg("line", { x1: L, x2: W - R, y1: Y(v), y2: Y(v), stroke: "var(--s2)", "stroke-width": 2 }), svg("text", { x: W - R + 6, y: Y(v) + 4 }, lang === "ur" ? `\u2067${T(t)}\u2069` : t));
  }
  const pts = r.lead.map((d, i) => [d, r.flow[i]]).filter((p) => p[1] != null);
  s.append(svg("path", { d: `M${X(pts[0][0])} ${Y(0)}` + pts.map(([d, v]) => `L${X(d)} ${Y(v)}`).join("") + `V${Y(0)}Z`, fill: "var(--s1)", opacity: 0.2 }));
  s.append(svg("polyline", { points: pts.map(([d, v]) => `${X(d)},${Y(v)}`).join(" "), fill: "none", stroke: "var(--s1)", "stroke-width": 3, "stroke-linejoin": "round" }));
  const hair = svg("line", { y1: TOP, y2: H - B, stroke: "var(--ink2)", visibility: "hidden" }), dot = svg("circle", { r: 4.5, fill: "var(--s1)", stroke: "var(--page)", "stroke-width": 2, visibility: "hidden" });
  const area = svg("rect", { x: L, y: TOP, width: W - L - R, height: H - TOP - B, fill: "transparent" });
  area.addEventListener("pointermove", (e) => {
    const b = s.getBoundingClientRect(), d = ((e.clientX - b.left) / b.width * W - L) / (W - L - R) * last;
    const [day, v] = pts.reduce((a, p) => (Math.abs(p[0] - d) < Math.abs(a[0] - d) ? p : a));
    hair.setAttribute("x1", X(day)); hair.setAttribute("x2", X(day)); dot.setAttribute("cx", X(day)); dot.setAttribute("cy", Y(v));
    [hair, dot].forEach((n) => n.setAttribute("visibility", "visible"));
    tip(e, `${num(v)} m³/s`, day === 0 ? T("today") : T("day {d}", { d: day }), T("2-year flood level {v}", { v: num(r.flood) }));
  });
  area.addEventListener("pointerleave", () => { untip(); [hair, dot].forEach((n) => n.setAttribute("visibility", "hidden")); });
  s.append(hair, dot, area);
  return el("div", {}, s, el("p", { class: "muted", style: "margin:0" }, T("Flow in cubic metres per second.")));
}

function whatif(id) {
  if (!server) return el("div", {}, el("h3", {}, T("What if the forecast changed?")), el("p", { class: "muted" }, T("This works in the version you run on your own computer.")));
  const out = el("p", { role: "status", class: "muted" }, T("Move a slider to see the rank change."));
  let timer, no = 0;
  const run = () => {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const mine = ++no;
      try {
        const r = await fetch("api/whatif", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ week: $("#week").value, district: id, rain: +rain.value, river: +riv.value }) });
        if (mine !== no) return;
        if (!r.ok) throw 0;
        const a = await r.json();
        out.textContent = T("Rank {a} becomes {b}. Chance {p} becomes {q}.", { a: a.before.rank, b: a.after.rank, p: pct(a.before.p), q: pct(a.after.p) });
      } catch { if (mine === no) out.textContent = T("The change could not be worked out. Check that the website is still running."); }
    }, 200);
  };
  const slider = (label) => {
    const v = el("output", {}, T("{v} times", { v: 1 })), i = el("input", { type: "range", min: 0, max: 5, step: 0.25, value: 1 });
    i.addEventListener("input", () => { v.textContent = T("{v} times", { v: i.value }); run(); });
    return [i, el("label", { style: "display:block" }, `${label}: `, v, i)];
  };
  const [rain, a] = slider(T("Rain forecast")), [riv, b] = slider(T("River forecast"));
  return el("div", {}, el("h3", {}, T("What if the forecast changed?")), a, b, out, el("p", { class: "muted" }, T("For exploration only. This is not a forecast.")));
}

// ----------------------------------------------------------------- other pages
async function drawLog() {
  const all = log = await getDecisions();
  $("#lognote").textContent = all.length ? T(server ? "Saved decisions: {n}." : "Saved decisions: {n}, kept in this browser only.", { n: all.length }) : T("No decisions yet. Accept or override a district on the weekly desk.");
  $("#csv").disabled = !all.length;
  $("#lognote").className = all.length ? "muted" : "empty";
  if (!all.length) $("#lognote").append(el("button", { type: "button", onclick: () => show("desk") }, T("Open the weekly desk")));
  $("#logtable").replaceChildren(...(all.length ? [
    el("thead", {}, el("tr", {}, ...["Saved", "Week", "Suggested", "Decision", "Sent to", "Reason"].map((t) => el("th", {}, T(t))))),
    el("tbody", {}, ...all.map((d) => el("tr", {}, ...[d.time.replace("T", " "), d.week, names[d.district] || d.district, T(d.action === "accept" ? "Accepted" : "Overridden"), names[d.replacement || d.district] || "", d.reason].map((t) => el("td", {}, t)))))] : []));
  return all;
}
$("#csv").addEventListener("click", async () => {
  if (server) { location.href = "api/decisions.csv"; return; }
  const F = ["id", "time", "week", "slots", "district", "district_name", "action", "replacement", "replacement_name", "reason"];
  const safe = (v) => { v = String(v ?? ""); if (/^[=+\-@\t\r]/.test(v)) v = "'" + v; return `"${v.replaceAll('"', '""')}"`; };
  const text = "\ufeff" + [F.join(","), ...local.read().map((d) => ({ ...d, district_name: english[d.district], replacement_name: english[d.replacement] })).map((d) => F.map((f) => safe(d[f])).join(","))].join("\r\n");
  const a = el("a", { href: URL.createObjectURL(new Blob([text], { type: "text/csv" })), download: "decisions.csv" });
  a.click(); URL.revokeObjectURL(a.href);
});

function drawResults() {
  const r = site.results || {}, page = $("#results"), body = el("section", { class: "page" }), g = r.grid;
  const cell = (c) => (/^(not )?supported$/.test(c) ? el("span", { class: "verdict" }, star(c === "supported"), c) : String(c));
  for (const t of r.tables || []) {
    body.append(el("h2", {}, t.title));
    if (t.bars) body.append(bars(t.bars));
    body.append(el("div", { class: "scroll" }, el("table", {}, el("thead", {}, el("tr", {}, ...t.head.map((h) => el("th", {}, h)))), el("tbody", {}, ...t.rows.map((q) => el("tr", {}, ...q.map((c) => el("td", {}, cell(c)))))))));
    if (t.note) body.append(el("p", { class: "muted" }, t.note));
  }
  body.append(el("div", { class: "notes" }, ...(r.sections || []).map((s) => el("div", {}, el("h2", {}, s.title), el("ul", {}, ...s.items.map((t) => el("li", {}, t)))))));
  page.replaceChildren(el("section", { class: "hero" },
    el("div", {}, lang === "ur" ? el("p", { lang: "ur", dir: "rtl" }, T("This page is in English.")) : null,
      el("h1", {}, g ? `${g[1].hits} of ${g[1].slots} slots reached a flooded district. The usual list managed ${g[0].hits}.` : r.title || "Results"),
      ...(g ? [el("p", {}, el("b", {}, r.title))] : []), ...(r.intro || []).map((t) => el("p", {}, t))),
    g ? el("div", { class: "grids" }, ...[...g].reverse().map(slotGrid)) : null), body);
}
// One star per slot; filled stars reached a district that flooded.
function slotGrid({ name, hits, slots: n }) {
  const COLS = 13, s = svg("svg", { viewBox: `0 0 ${COLS * 28} ${Math.ceil(n / COLS) * 28}`, role: "img", "aria-label": `${name}: ${hits} of ${n} slots reached a flooded district` });
  for (let i = 0; i < n; i++) s.append(svg("path", { d: STAR, transform: `translate(${14 + 28 * (i % COLS)} ${14 + 28 * Math.floor(i / COLS)}) scale(.9)`, class: i < hits ? "on" : "" }));
  return el("div", {}, el("b", {}, String(hits)), el("span", {}, name), s);
}
function bars(data) {
  const max = Math.max(...data.map((d) => d.high), 0.01), at = (v) => `${100 * v / max}%`;
  return el("div", { class: "bars", "aria-hidden": "true" }, ...data.map((d) => {
    const row = el("div", {}, el("span", {}, d.name), el("i", {}, el("span", { class: "fill", style: `width:${at(d.value)}` }),
      el("span", { class: "span", style: `left:${at(d.low)};width:${at(d.high - d.low)}` }), el("span", { class: "val", style: `left:${at(d.high)}` }, (d.value * 100).toFixed(1) + "%")));
    row.addEventListener("pointermove", (e) => tip(e, `${(d.value * 100).toFixed(1)}%`, d.name, `95% interval ${(d.low * 100).toFixed(1)} to ${(d.high * 100).toFixed(1)}`));
    row.addEventListener("pointerleave", untip);
    return row;
  }));
}

// ------------------------------------------------------------------- language
let fill;
function setLang(to) {
  lang = to;
  document.documentElement.lang = to;
  document.documentElement.dir = to === "ur" ? "rtl" : "ltr";
  document.querySelectorAll("[data-t]").forEach((n) => { n.textContent = T(n.dataset.t); });
  document.querySelectorAll("[data-label]").forEach((n) => n.setAttribute("aria-label", T(n.dataset.label)));
  $("#lang").textContent = to === "ur" ? "English" : "اردو";
  $("#lang").lang = to === "ur" ? "en" : "ur";
  const place = (name) => (to === "ur" && UR_PLACES[name]) || name;
  site.districts.forEach((d) => {
    english[d.id] = d.name; names[d.id] = place(d.name); provinces[d.id] = place(d.province);
    document.getElementById(d.id).setAttribute("aria-label", names[d.id]);
  });
  $("#legend").replaceChildren(...LEVELS.map((l) => el("span", {}, el("i", { style: `background:var(${l[1]})` }), ltr(T(l[2])))),
    el("span", {}, star(false), T("suggested, by rank")), el("span", { id: "dotkey", hidden: true }, el("i", { class: "dot" }), T("flood reported")));
  const at = weekBox.value;
  fill();
  if (at) weekBox.value = at;
  ask();
  drawResults();
}
$("#lang").addEventListener("click", () => {
  const to = lang === "ur" ? "en" : "ur";
  localStorage.setItem("sailabdesk-lang", to);
  setLang(to);
  rows.forEach((x) => { x.province = provinces[x.id]; });
  draw();
  if (!$("#log").hidden) drawLog();
});

// ---------------------------------------------------------------------- start
function show(page) {
  for (const id of ["desk", "log", "results"]) $("#" + id).hidden = id !== page;
  document.querySelectorAll("nav button").forEach((b) => (b.dataset.page === page ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current")));
  if (page === "log") drawLog();
  if (page === "desk") ribbon();
  scrollTo(0, 0);
}
document.querySelector(".brand").addEventListener("click", (e) => { e.preventDefault(); show("desk"); });
document.querySelectorAll("nav button").forEach((b) => b.addEventListener("click", () => show(b.dataset.page)));

(async function start() {
  const r = await fetch("data/site.json");
  if (!r.ok) { $("#summary").textContent = T("The website data could not be loaded. Run scripts/run_all.py, then reload."); return; }
  site = await r.json();
  const map = $("#map"), shapes = svg("g"), dots = svg("g", { id: "dots" });
  map.setAttribute("viewBox", site.viewBox.join(" "));
  for (const d of site.districts) {
    const p = svg("path", { d: d.path, id: d.id, tabindex: 0, role: "button" });
    const t = (e) => byId[d.id] && tip(e, T("{p} chance", { p: pct(byId[d.id].p) }), names[d.id], provinces[d.id], T("Rain, 5 days: {v}", { v: mm(byId[d.id].rain5) }));
    p.addEventListener("pointermove", t); p.addEventListener("focus", t); p.addEventListener("pointerleave", untip); p.addEventListener("blur", untip);
    p.addEventListener("click", () => district(d.id, true));
    p.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); district(d.id, true); } });
    shapes.append(p);
  }
  map.append(shapes, dots);
  const years = [...new Set(site.weeks.map((w) => w.week.slice(0, 4)))];
  fill = () => weekBox.replaceChildren(...site.weeks.filter((w) => w.week.startsWith(year)).map((w) => el("option", { value: w.week }, nice(w.week))));
  const pickYear = (y) => {
    year = y;
    document.querySelectorAll("#year button").forEach((b) => b.setAttribute("aria-pressed", b.textContent === y));
  };
  $("#year").append(...years.map((y) => el("button", { type: "button", onclick: () => { pickYear(y); fill(); loadWeek(); } }, y)));
  pickYear(years[years.length - 1]);
  setLang(localStorage.getItem("sailabdesk-lang") === "ur" ? "ur" : "en");
  $("#slots").value = site.slots;
  $("#week").addEventListener("change", loadWeek);
  $("#slots").addEventListener("change", () => { $("#slots").value = slots(); draw(); });
  $("#reveal").addEventListener("change", draw);
  const count = (n) => { $("#slots").value = slots() + n; draw(); };
  $("#less").addEventListener("click", () => count(-1));
  $("#more").addEventListener("click", () => count(1));
  $("#find").addEventListener("input", table);
  new ResizeObserver(ribbon).observe($("#river"));
  const step = (n) => { $("#week").selectedIndex += n; loadWeek(); };
  $("#prev").addEventListener("click", () => step(-1));
  $("#next").addEventListener("click", () => step(1));
  log = await getDecisions();
  await loadWeek();
})();
