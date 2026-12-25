"use strict";
const $ = (s) => document.querySelector(s);
const SVG = "http://www.w3.org/2000/svg";
const LEVELS = [[0.02, "--q0", "under 2%"], [0.05, "--q1", "2–5%"], [0.15, "--q2", "5–15%"], [0.3, "--q3", "15–30%"], [2, "--q4", "30% or more"]];
let site, rows = [], byId = {};
const names = {}, provinces = {};
let selected = null, server = true, loadNo = 0;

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
  t.replaceChildren(el("b", {}, lines[0]), ...lines.slice(1).map((l) => el("div", { class: "muted" }, l)));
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
  if (!server) return local.add(d);
  const r = await fetch("api/decisions", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(d) });
  if (!r.ok) throw new Error(T("The decision was not saved. Check the replacement and reason, then try again."));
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

function draw() {
  const k = slots(), top = ranked().slice(0, k), pick = new Set(top.map((x) => x.id)), show = $("#reveal").checked;
  document.querySelectorAll("#map path").forEach((p) => {
    p.style.fill = colour(byId[p.id].p);
    p.classList.toggle("pick", pick.has(p.id));
  });
  document.querySelectorAll("#map path.pick").forEach((p) => p.parentNode.append(p));   // outlines on top
  const centre = (id) => { const b = document.getElementById(id).getBBox(); return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; };
  const marks = show ? rows.filter((x) => x.reports && !pick.has(x.id)).map((x) => {
    const c = centre(x.id);
    return svg("circle", { cx: c.x, cy: c.y, r: 7, class: "flood" });
  }) : [];
  [...top].reverse().forEach((x) => {                  // rank 1 drawn last, on top
    const c = centre(x.id), g = svg("g");
    g.append(svg("circle", { cx: c.x, cy: c.y, r: 14, class: show && x.reports ? "rank hit" : "rank" }),
      svg("text", { x: c.x, y: c.y + 6, "text-anchor": "middle" }, top.indexOf(x) + 1));
    marks.push(g);
  });
  $("#dots").replaceChildren(...marks);
  $("#dotkey").hidden = !show;
  const said = [T("Preparing {k} of {n} districts for the week after {d}.", { k, n: rows.length, d: nice($("#week").value) })];
  if (show) {
    const flooded = rows.filter((x) => x.reports);
    if (flooded.length) {
      said.push(T("News reported floods in {f} districts; this list covered {h}.", { f: flooded.length, h: flooded.filter((x) => pick.has(x.id)).length }));
      if (k === site.slots) said.push(T("Always choosing the usual {k} would have covered {u}.", { k, u: flooded.filter((x) => x.usual).length }));
    } else said.push(T("No floods were reported that week."));
  }
  $("#summary").textContent = said.join(" ");
  const w = site.weeks.find((x) => x.week === $("#week").value), use = Math.min(30, w.planned);
  $("#plan").replaceChildren(T("Forecast timing: use {n} of the season's {b} slots this week.", { n: w.planned, b: w.budget }), ...(use > 0 && use !== k
    ? [" ", el("button", { type: "button", onclick: () => { $("#slots").value = use; draw(); } }, T("Use {n}", { n: use }))] : []));
  $("#list").replaceChildren(...top.map((x, i) => item(x, i)));
  table();
  if (selected) district(selected, false);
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
      form.hidden = true; say(T("Replaced with {d}. Saved to the log.", { d: names[other.value] }));
    } catch (err) { say(err.message, true); }
  } }, el("label", {}, T("Send help here instead"), other), el("label", {}, T("Reason"), why), el("div", {}, el("button", { class: "primary" }, T("Save override"))));
  li.append(
    el("div", { class: "row" },
      el("span", {}, `${i + 1}. `, el("button", { class: "link", type: "button", onclick: () => district(x.id, true) }, names[x.id])),
      el("span", {}, T("{p} chance", { p: pct(x.p) }))),
    el("p", { class: "muted", style: "margin:2px 0 0" }, x.why.filter((w) => w[1] > 0).slice(0, 2).map((w) => T(w[0])).join(lang === "ur" ? "۔ " : ". ") || T("No single strong reason")),
    el("div", { class: "actions" },
      el("button", { type: "button", onclick: async () => {
        try { await save({ ...base(), action: "accept", reason: "" }); form.hidden = true; say(T("Accepted. Saved to the log.")); } catch (err) { say(err.message, true); }
      } }, T("Accept")),
      el("button", { type: "button", onclick: () => { form.hidden = !form.hidden; } }, T("Override"))),
    form, msg);
  return li;
}

function table() {
  const show = $("#reveal").checked;
  $("#table").replaceChildren(
    el("thead", {}, el("tr", {}, el("th", {}, T("District")), el("th", {}, T("Province")), el("th", { class: "n" }, T("Chance")), el("th", { class: "n" }, T("Rain, 5 days (mm)")),
      el("th", { class: "n" }, T("River against flood level")), show ? el("th", { class: "n" }, T("Flood reports")) : null)),
    el("tbody", {}, ...ranked().map((x) => el("tr", {}, el("td", {}, names[x.id]), el("td", {}, x.province), el("td", { class: "n" }, pct(x.p)), el("td", { class: "n" }, num(x.rain5)),
      el("td", { class: "n" }, x.river ? Math.round(100 * Math.max(...x.river.flow.filter((f) => f != null)) / x.river.flood) + "%" : T("no data")), show ? el("td", { class: "n" }, String(x.reports)) : null))));
}

// ------------------------------------------------------------- district detail
function district(id, jump) {
  selected = id;
  const x = byId[id], box = $("#district"), rank = ranked().findIndex((r) => r.id === id) + 1;
  const biggest = Math.max(...x.why.map((w) => Math.abs(w[1])), 0.01);
  box.hidden = false;
  box.replaceChildren(
    el("div", { class: "row" }, el("h2", {}, names[id] === x.province ? names[id] : `${names[id]}${lang === "ur" ? "،" : ","} ${x.province}`), el("button", { type: "button", onclick: () => { selected = null; box.hidden = true; } }, T("Close"))),
    el("p", {}, T("Ranked {r} of {n}, with a {p} estimated chance of a reported flood in the next {h} days.", { r: rank, n: rows.length, p: pct(x.p), h: site.horizon })),
    el("div", { class: "grid2" },
      el("div", {}, el("h3", {}, T("Inputs")), el("table", {}, el("tbody", {}, ...[
        ["Rain forecast, 5 days", mm(x.rain5)], ["Rain forecast, 10 days", mm(x.rain10)],
        ["5-day rain against normal", x.rain5x == null ? T("no data") : T("{v} times", { v: num(x.rain5x) })],
        ["Flooded weeks per year, so far", num(x.past)], ["Flood reported last week", T(x.last ? "Yes" : "No")],
      ].map(([a, b]) => el("tr", {}, el("td", {}, T(a)), el("td", { class: "n" }, b)))))),
      el("div", {}, el("h3", {}, T("What moved this score")), el("table", {}, el("tbody", {}, ...x.why.map(([t, v]) => {
        const bar = svg("svg", { width: 70, height: 12, "aria-hidden": "true" });
        bar.append(svg("rect", { x: 0, y: 1, height: 10, rx: 3, width: Math.max(3, 70 * Math.abs(v) / biggest), fill: v > 0 ? "var(--s2)" : "var(--s1)" }));
        return el("tr", {}, el("td", {}, T(t)), el("td", {}, bar), el("td", { style: "white-space:nowrap" }, T(v > 0 ? "raises" : "lowers")));
      })))),
      el("div", {}, el("h3", {}, T("River forecast at the largest river point")), x.river ? river(x.river) : el("p", { class: "muted" }, T("No river point in this district."))),
      whatif(id)));
  if (jump) box.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
}

function river(r) {
  const W = 420, H = 210, L = 58, R = 96, TOP = 14, B = 34, vals = r.flow.filter((v) => v != null);
  const max = Math.max(...vals, r.flood) * 1.12, last = r.lead[r.lead.length - 1];
  const X = (d) => L + (W - L - R) * d / last, Y = (v) => H - B - (H - TOP - B) * v / max;
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img", style: "width:100%;max-width:480px",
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
  s.append(svg("polyline", { points: pts.map(([d, v]) => `${X(d)},${Y(v)}`).join(" "), fill: "none", stroke: "var(--s1)", "stroke-width": 2, "stroke-linejoin": "round" }));
  const hair = svg("line", { y1: TOP, y2: H - B, stroke: "var(--axis)", visibility: "hidden" }), dot = svg("circle", { r: 4.5, fill: "var(--s1)", stroke: "var(--surface)", "stroke-width": 2, visibility: "hidden" });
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
  const all = await getDecisions();
  $("#lognote").textContent = all.length ? T(server ? "Saved decisions: {n}." : "Saved decisions: {n}, kept in this browser only.", { n: all.length }) : T("No decisions yet. Accept or override a district on the weekly desk.");
  $("#csv").disabled = !all.length;
  $("#logtable").replaceChildren(...(all.length ? [
    el("thead", {}, el("tr", {}, ...["Saved", "Week", "Suggested", "Decision", "Sent to", "Reason"].map((t) => el("th", {}, T(t))))),
    el("tbody", {}, ...all.map((d) => el("tr", {}, ...[d.time.replace("T", " "), d.week, names[d.district] || d.district, T(d.action === "accept" ? "Accepted" : "Overridden"), names[d.replacement || d.district] || "", d.reason].map((t) => el("td", {}, t)))))] : []));
  return all;
}
$("#csv").addEventListener("click", async () => {
  if (server) { location.href = "api/decisions.csv"; return; }
  const F = ["id", "time", "week", "slots", "district", "district_name", "action", "replacement", "replacement_name", "reason"];
  const english = Object.fromEntries(site.districts.map((d) => [d.id, d.name]));
  const safe = (v) => { v = String(v ?? ""); if (/^[=+\-@\t\r]/.test(v)) v = "'" + v; return `"${v.replaceAll('"', '""')}"`; };
  const text = "\ufeff" + [F.join(","), ...local.read().map((d) => ({ ...d, district_name: english[d.district], replacement_name: english[d.replacement] })).map((d) => F.map((f) => safe(d[f])).join(","))].join("\r\n");
  const a = el("a", { href: URL.createObjectURL(new Blob([text], { type: "text/csv" })), download: "decisions.csv" });
  a.click(); URL.revokeObjectURL(a.href);
});

function drawResults() {
  const r = site.results || {}, page = $("#results");
  page.replaceChildren(...(lang === "ur" ? [el("p", { lang: "ur", dir: "rtl" }, T("This page is in English."))] : []), el("h2", {}, r.title || "Results"), ...(r.intro || []).map((t) => el("p", {}, t)));
  for (const t of r.tables || []) {
    page.append(el("h3", {}, t.title));
    if (t.bars) page.append(bars(t.bars, t.unit));
    page.append(el("div", { class: "scroll" }, el("table", {}, el("thead", {}, el("tr", {}, ...t.head.map((h) => el("th", {}, h)))), el("tbody", {}, ...t.rows.map((q) => el("tr", {}, ...q.map((c) => el("td", {}, String(c)))))))));
    if (t.note) page.append(el("p", { class: "muted" }, t.note));
  }
  for (const s of r.sections || []) page.append(el("h3", {}, s.title), el("ul", {}, ...s.items.map((t) => el("li", {}, t))));
}
function bars(data) {
  const W = 760, L = 190, R = 60, H = 34, max = Math.max(...data.map((d) => d.high), 0.01), X = (v) => L + (W - L - R) * v / max;
  const s = svg("svg", { viewBox: `0 0 ${W} ${data.length * H + 6}`, class: "chart", role: "img", style: "width:100%", "aria-label": "Share of flooded district-weeks covered by each method; the table below has the same numbers" });
  data.forEach((d, i) => {
    const y = i * H + 8, g = svg("g", { tabindex: 0 });
    g.append(svg("rect", { x: 0, y: y - 4, width: W, height: H - 4, fill: "transparent" }), svg("text", { x: L - 10, y: y + 14, "text-anchor": "end" }, d.name),
      svg("rect", { x: L, y, width: Math.max(2, X(d.value) - L), height: 18, rx: 4, fill: "var(--s1)" }),
      svg("line", { x1: X(d.low), x2: X(d.high), y1: y + 9, y2: y + 9, stroke: "var(--ink)", "stroke-width": 1.5 }),
      svg("text", { x: X(d.high) + 8, y: y + 14 }, (d.value * 100).toFixed(1) + "%"));
    const t = (e) => tip(e, `${(d.value * 100).toFixed(1)}%`, d.name, `95% interval ${(d.low * 100).toFixed(1)} to ${(d.high * 100).toFixed(1)}`);
    g.addEventListener("pointermove", t); g.addEventListener("focus", t); g.addEventListener("pointerleave", untip); g.addEventListener("blur", untip);
    s.append(g);
  });
  return s;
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
    names[d.id] = place(d.name); provinces[d.id] = place(d.province);
    document.getElementById(d.id).setAttribute("aria-label", names[d.id]);
  });
  $("#legend").replaceChildren(...LEVELS.map((l) => el("span", {}, el("i", { style: `background:var(${l[1]})` }), ltr(T(l[2])))),
    el("span", {}, el("i", { class: "box" }, "1"), T("suggested, by rank")), el("span", { id: "dotkey", hidden: true }, el("i", { class: "dot" }), T("flood reported")));
  const at = $("#week").value;
  fill();
  if (at) $("#week").value = at;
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
}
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
  $("#year").append(...years.map((y) => el("option", {}, y)));
  fill = () => $("#week").replaceChildren(...site.weeks.filter((w) => w.week.startsWith($("#year").value)).map((w) => el("option", { value: w.week }, nice(w.week))));
  $("#year").value = years[years.length - 1];
  setLang(localStorage.getItem("sailabdesk-lang") === "ur" ? "ur" : "en");
  $("#slots").value = site.slots;
  $("#year").addEventListener("change", () => { fill(); loadWeek(); });
  $("#week").addEventListener("change", loadWeek);
  $("#slots").addEventListener("change", () => { $("#slots").value = slots(); draw(); });
  $("#reveal").addEventListener("change", draw);
  const step = (n) => { $("#week").selectedIndex += n; loadWeek(); };
  $("#prev").addEventListener("click", () => step(-1));
  $("#next").addEventListener("click", () => step(1));
  await getDecisions();
  await loadWeek();
})();
