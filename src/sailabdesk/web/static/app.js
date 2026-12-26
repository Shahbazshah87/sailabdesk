"use strict";
const $ = (s) => document.querySelector(s);
const SVG = "http://www.w3.org/2000/svg";
const LEVELS = [[0.02, "--q0", "under 2%"], [0.05, "--q1", "2–5%"], [0.15, "--q2", "5–15%"], [0.3, "--q3", "15–30%"], [0.5, "--q4", "30–50%"], [2, "--q5", "50% or more"]];
let site, rows = [], byId = {}, log = [], year = "";
const names = {}, provinces = {}, english = {}, paths = {};
let chosen = null, server = true, loadNo = 0;

// Names on the map: text, longitude, latitude, and the narrowest map (in pixels) that shows it.
const PROVINCES = [["Balochistan", 65.2, 27.75, 0], ["Sindh", 68.95, 26.15, 0], ["Punjab", 72.45, 30.75, 0], ["Khyber Pakhtunkhwa", 71.35, 35.3, 520], ["Gilgit Baltistan", 74.9, 35.75, 520]];
const OUTSIDE = [["Afghanistan", 64.2, 30.5, 0], ["Iran", 61.35, 27.7, 0], ["India", 73.7, 26.4, 0]];
const CITIES = [["Karachi", 67.01, 24.86, 0], ["Lahore", 74.34, 31.55, 0], ["Islamabad", 73.05, 33.69, 0], ["Quetta", 67.0, 30.19, 0], ["Peshawar", 71.57, 34.01, 0], ["Multan", 71.47, 30.2, 420],
  ["Hyderabad", 68.37, 25.39, 420], ["Sukkur", 68.86, 27.7, 420], ["Gwadar", 62.33, 25.13, 420], ["Gilgit", 74.31, 35.92, 420], ["D. I. Khan", 70.9, 31.83, 520], ["Khuzdar", 66.61, 27.81, 520], ["Chitral", 71.79, 35.85, 520]];
const WATER = [["Arabian Sea", 64.5, 24.55, 0, 0], ["Indus", 70.42, 29.6, 520, -52], ["Sutlej", 72.45, 29.62, 520, -24], ["Chenab", 72.35, 31.45, 520, -47], ["Ravi", 73.1, 30.98, 620, -32]];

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
const date = (iso, days, o) => { const d = new Date(iso + "T00:00"); d.setDate(d.getDate() + days); return [new Intl.DateTimeFormat(lang === "ur" ? "ur-PK-u-nu-latn" : "en-GB", o), d]; };
const nice = (iso) => { const [f, d] = date(iso, 0, { day: "numeric", month: "long", year: "numeric" }); return f.format(d); };
// Decisions are made on a Monday and cover Tuesday to the next Monday.
const span = (iso, o = {}) => { const [f, a] = date(iso, 1, { day: "numeric", month: "long", ...o }), [, b] = date(iso, site.horizon); return f.formatRange(a, b).replace(/(\d+)\s*–\s*(\d+)/, lang === "ur" ? "\u2066$1–$2\u2069" : "$1–$2"); };
const colour = (p) => `var(${LEVELS.find((l) => p < l[0])[1]})`;
const slots = () => Math.min(30, Math.max(1, Math.round(+$("#slots").value) || site.slots));
const order = (chance) => [...rows].sort((a, b) => chance(b) - chance(a) || (a.id < b.id ? -1 : 1));
// The new model covers only the years of the second study; the test years keep the old one.
let wanted = "new";
const both = () => !!(site.new && rows[0]?.new);
const model = () => (both() ? wanted : "old");
// How much the number of people counts: the score is multiplied by population to this power.
let aim = 0;
const weight = () => (both() ? site.new.weights[aim] : 0);
const by = (which, w = weight()) => (x) => (w ? x[which].raw * site.new.people[x.id] ** w : x[which].p);
const ranked = () => order(by(model()));
const crowd = (id) => { const n = site.new.people[id]; return n >= 1e6 ? T("{n} million people", { n: num(n / 1e6) }) : T("{n} thousand people", { n: num(Math.round(n / 1e3)) }); };
const planned = (w) => (model() === "new" ? w.planned_new : w.planned);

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
const weekBox = $("#week"), yearBox = $("#year");
async function loadWeek() {
  const mine = ++loadNo, week = weekBox.value;
  const r = await fetch(`data/week-${week}.json`);
  if (mine !== loadNo) return;                       // a newer choice was made meanwhile
  if (!r.ok) { $("#summary").textContent = T("This week could not be loaded. Restart the website and try again."); return; }
  rows = await r.json();
  rows.forEach((x) => { x.province = provinces[x.id]; x.old = { p: x.p, raw: x.raw, why: x.why }; });
  byId = Object.fromEntries(rows.map((x) => [x.id, x]));
  $("#prev").disabled = weekBox.selectedIndex === 0;
  $("#next").disabled = weekBox.selectedIndex === weekBox.options.length - 1;
  draw();
}

function modelNote() {
  const n = site.new;
  $("#modelbox").hidden = $("#aimbox").hidden = !n;
  if (!n) return;
  $("#model").value = model(); $("#model").disabled = $("#aim").disabled = !both(); $("#aim").value = both() ? aim : 0;
  $("#modelnote").replaceChildren(...(both()
    ? [T("The new model also reads the rain and river forecasts of districts upstream and next door. The slider sets how much the number of people counts. What each choice gains is shown under the map. It is promising, not proven.")]
    : [T("2025 and 2026 were the test years. They were used once, with the old model, so the new model and the slider are switched off for them."), " ", el("button", { type: "button", class: "link", onclick: () => { yearBox.value = Math.max(...n.years); yearBox.dispatchEvent(new Event("change")); } }, T("See the new model in {y}", { y: Math.max(...n.years) }))]));
}
// Which districts the choice of model changes, for the same number of places.
function changed(top, k) {
  if (!both()) return "";
  const other = weight() ? "chance" : model() === "new" ? "old" : "new", there = order(weight() ? by(model(), 0) : by(other)).slice(0, k), list = (a, b) => a.filter((x) => !b.includes(x)).map((x) => names[x.id]).join(lang === "ur" ? "، " : ", ");
  const added = list(top, there);
  if (other === "chance") return !added ? T("Ranking by chance alone gives the same districts.") : T("Compared with ranking by chance alone, this list adds {a} and leaves out {b}.", { a: added, b: list(there, top) });
  return !added ? T("Both models choose the same districts.") : T(other === "old" ? "Compared with the old model, this list adds {a} and leaves out {b}." : "Compared with the new model, this list adds {a} and leaves out {b}.", { a: added, b: list(there, top) });
}

// Totals of both years for the chosen setting, always for the study's five slots.
function score() {
  const n = site.new, r = both() && n.reached, m = model(), other = m === "new" ? "old" : "new", line = (name, x) => el("tr", {}, el("td", {}, name), el("td", { class: "n" }, num(x.districts)), el("td", { class: "n" }, pct(x.people)));
  $("#score").replaceChildren(...(r ? [el("h3", {}, T("2023 and 2024 together, {k} districts a week", { k: site.slots })), el("table", {},
    el("thead", {}, el("tr", {}, el("th", {}, T("List")), el("th", { class: "n" }, T("Flooded districts reached, of {s}", { s: n.slots })), el("th", { class: "n" }, T("People in flooded districts covered")))),
    el("tbody", {}, line(T(m === "new" ? "This setting, new model" : "This setting, old model"), r[m][aim]), line(T(other === "new" ? "This setting, new model" : "This setting, old model"), r[other][aim]), line(T("Usual districts"), r.usual)))] : []));
}

function draw() {
  rows.forEach((x) => { const m = x[model()]; x.p = m.p; x.why = m.why; });
  modelNote();
  score();
  const k = slots(), top = ranked().slice(0, k), show = $("#reveal").checked, week = weekBox.value;
  $("#title").textContent = T("Where to send help, {d}", { d: span(week, { year: "numeric" }) });
  $("#issued").textContent = T("Uses only forecasts issued by Monday {d}.", { d: nice(week) });
  $("#seasonhead").textContent = T("The {y} monsoon, week by week", { y: year });
  map(top, show);
  summary(top, k, show);
  const w = site.weeks.find((x) => x.week === week), use = Math.min(30, planned(w));
  $("#plan").replaceChildren(T("If help can be saved for worse weeks, the forecast would use {n} of the season's {b} places this week.", { n: planned(w), b: w.budget }), ...(use > 0 && use !== k
    ? [" ", el("button", { type: "button", class: "link", onclick: () => { $("#slots").value = use; draw(); } }, T("Show {n}", { n: use }))] : []));
  $("#changed").textContent = changed(top, k);
  $("#list").replaceChildren(el("thead", {}, el("tr", {}, el("th", { class: "n" }, T("No.")), el("th", {}, T("District and main reason")), el("th", { class: "n" }, T("Chance")), show ? el("th", {}, T("Flood?")) : null, el("th", { class: "do" }, T("Decision")))),
    el("tbody", {}, ...top.flatMap((x, i) => item(x, i, show))));
  season();
  table();
  district(chosen || top[0].id, false);
}

// ------------------------------------------------------------------------ map
// Text and lines keep the same size on screen, so everything is redrawn when the width changes.
function map(top, show) {
  const box = $("#map"), wide = box.clientWidth, [w, n, sx, sy] = site.map.proj, [, , W, H] = site.viewBox;
  if (!wide) return;
  let u = W / wide;
  const pad = Math.max(28, 17 * u), full = W + 2 * pad;
  u = full / wide;
  box.setAttribute("viewBox", `${-pad} ${-pad} ${full} ${H + 2 * pad}`);
  const X = (lon) => (lon - w) * sx, Y = (lat) => (n - lat) * sy, line = (c, x1, y1, x2, y2) => svg("line", { class: c, x1, y1, x2, y2, "stroke-width": u });
  const under = box.querySelector(".under"), over = box.querySelector(".over");

  // graticule, every four degrees
  const deg = [], grid = [], small = 10.5 * u;
  for (let lon = 64; lon <= 76; lon += 4) { grid.push(line("grid", X(lon), -pad, X(lon), H + pad)); deg.push(svg("text", { class: "deg halo", x: X(lon) + 3 * u, y: H + pad - 4 * u, "font-size": small, "stroke-width": 2.5 * u }, `${lon}°E`)); }
  for (let lat = 24; lat <= 36; lat += 4) { grid.push(line("grid", -pad, Y(lat), W + pad, Y(lat))); deg.push(svg("text", { class: "deg halo", x: W + pad - 4 * u, y: Y(lat) - 3 * u, "text-anchor": "end", "font-size": small, "stroke-width": 2.5 * u }, `${lat}°N`)); }
  under.replaceChildren(...grid);
  box.querySelectorAll(".area").forEach((p) => { p.style.fill = colour(byId[p.id].p); p.setAttribute("stroke-width", 0.5 * u); });

  const hatch = svg("pattern", { id: "hatch", patternUnits: "userSpaceOnUse", width: 5 * u, height: 5 * u, patternTransform: "rotate(45)" });
  hatch.append(svg("rect", { width: 2.6 * u, height: 5 * u, fill: "#fff", opacity: 0.75 }), svg("rect", { x: 0.6 * u, width: 1.4 * u, height: 5 * u, fill: "var(--blue)" }));
  over.replaceChildren(hatch,
    ...(show ? rows.filter((x) => x.reports).map((x) => svg("path", { d: paths[x.id], fill: "url(#hatch)" })) : []),
    ...site.map.rivers.map((r) => svg("path", { d: r.path, class: "river", "stroke-width": (r.name === "Indus" ? 2 : 1.1) * u })),
    ...site.map.provinces.map((d) => svg("path", { d, class: "province", "stroke-width": 0.9 * u })),
    svg("path", { class: "hi", "stroke-width": 2.2 * u }), ...deg);

  // rank numbers first; a name is left out where it would cover one
  const centre = (id) => { const b = document.getElementById(id).getBBox(); return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; };
  const at = apart(top.map((x) => centre(x.id)), 19 * u), taken = at.map((c) => [c.x - 10 * u, c.y - 10 * u, c.x + 10 * u, c.y + 10 * u]);
  const name = (text, c, x, y, size, anchor = "middle", more = {}) => {
    const words = (lang === "ur" && UR_PLACES[text]) || text, at = { x, y, "text-anchor": anchor, "font-size": size * u, ...more };
    const t = svg("text", { class: `${c} halo`, "stroke-width": 2.8 * u, ...at }, words);
    over.append(t);
    const b = t.getBBox(), r = [b.x, b.y, b.x + b.width, b.y + b.height];
    if (taken.some((q) => r[0] < q[2] && r[2] > q[0] && r[1] < q[3] && r[3] > q[1])) { t.remove(); return false; }
    taken.push(r);
    over.append(svg("text", { class: c, ...at }, words));
    return true;
  };
  for (const [t, lon, lat, min] of CITIES) {
    if (wide < min) continue;
    const x = X(lon), y = Y(lat) + 3.5 * u;
    if (name(t, "city", x + 5 * u, y, 11, "start") || name(t, "city", x - 5 * u, y, 11, "end")) over.append(svg("circle", { cx: x, cy: Y(lat), r: 2 * u, fill: "#111" }));
  }
  for (const [t, lon, lat, min] of PROVINCES) if (wide >= min) name(t, "name", X(lon), Y(lat), wide < 520 ? 11 : 12.5);
  for (const [t, lon, lat, min] of OUTSIDE) if (wide >= min) name(t, "out", X(lon), Y(lat), 12);
  for (const [t, lon, lat, min, turn] of WATER) if (wide >= min) name(t, "water", X(lon), Y(lat), turn ? 11 : 12, "middle", turn && lang !== "ur" ? { transform: `rotate(${turn} ${X(lon)} ${Y(lat)})` } : {});

  // scale bar
  const km = (sy / 111.2) * 100, bx = -pad + 14 * u, by = H + pad - 16 * u;
  over.append(...[0, 1].map((i) => svg("rect", { x: bx + i * km, y: by, width: km, height: 4 * u, fill: i ? "#fff" : "#111", stroke: "#111", "stroke-width": 0.8 * u })),
    ...(wide < 520 ? [["0", 0], ["200 km", 2]] : [["0", 0], ["100", 1], ["200 km", 2]]).map(([t, i]) => svg("text", { x: bx + i * km, y: by - 4 * u, "text-anchor": i ? "middle" : "start", "font-size": small }, t)));

  at.forEach((c) => { if (Math.hypot(c.x - c.x0, c.y - c.y0) > 6 * u) over.append(svg("line", { x1: c.x0, y1: c.y0, x2: c.x, y2: c.y, stroke: "#111", "stroke-width": 1.2 * u })); });
  at.forEach((c, i) => over.append(svg("circle", { cx: c.x, cy: c.y, r: 9 * u, class: show && top[i].reports ? "rank hit" : "rank", "stroke-width": 1.2 * u }), svg("text", { x: c.x, y: c.y + 4 * u, "text-anchor": "middle", "font-size": 11.5 * u }, i + 1)));
  $("#floodkey").hidden = !show;
}
const place = (id) => (names[id] === provinces[id] ? names[id] : `${names[id]}${lang === "ur" ? "،" : ","} ${provinces[id]}`);
const outline = (id) => { const h = $("#map .hi"); if (h) h.setAttribute("d", paths[id] || ""); };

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

function summary(top, k, show) {
  const flooded = rows.filter((x) => x.reports), hits = (list) => list.filter((x) => x.reports).length;
  $("#summary").textContent = !show ? T("Decide first, then tick the box to see what was reported.")
    : !flooded.length ? T("No floods were reported that week.")
      : T("News reported floods in {f} districts. This list reached {h} of {k}.", { f: flooded.length, h: hits(top), k })
        + (both() ? " " + T(model() === "new" ? "The old model would have reached {o}." : "The new model would have reached {o}.", { o: hits(order(by(model() === "new" ? "old" : "new")).slice(0, k)) }) : "")
        + (k === site.slots ? " " + T("The usual {k} would have reached {u}.", { k, u: hits(rows.filter((x) => x.usual)) }) : "");
}

function item(x, i, show) {
  const msg = el("p", { role: "status", hidden: true }), say = (text, bad) => { msg.textContent = text; msg.className = bad ? "error" : "muted"; msg.hidden = false; open(); };
  const base = () => ({ week: weekBox.value, slots: slots(), district: x.id });
  const options = ranked().slice(slots()).sort((a, b) => names[a.id].localeCompare(names[b.id])).map((o) => el("option", { value: o.id }, names[o.id]));
  const other = el("select", {}, el("option", { value: "" }, T("Choose a district")), ...options);
  const why = el("input", { type: "text", maxlength: 500, placeholder: T("For example: relief already in place") });
  const form = el("form", { hidden: true, onsubmit: async (e) => {
    e.preventDefault();
    if (!other.value || !why.value.trim()) return say(T("Choose a district and write a reason."), true);
    try {
      await save({ ...base(), action: "override", replacement: other.value, reason: why.value.trim() });
      form.hidden = true; mark("override"); say(T("Replaced with {d}. Saved to the log.", { d: names[other.value] }));
    } catch (err) { say(err.message, true); }
  } }, el("label", {}, T("Send help here instead"), other), el("label", {}, T("Reason"), why), el("button", {}, T("Save")));
  const yes = el("button", { type: "button", onclick: async () => {
    try { await save({ ...base(), action: "accept", reason: "" }); form.hidden = true; mark("accept"); say(T("Accepted. Saved to the log.")); } catch (err) { say(err.message, true); }
  } }, T("Accept"));
  const swap = el("button", { type: "button", onclick: () => { form.hidden = !form.hidden; open(); } }, T("Replace"));
  const mark = (a) => { yes.setAttribute("aria-pressed", a === "accept"); swap.setAttribute("aria-pressed", a === "override"); };
  const row = el("tr", { onpointerenter: () => outline(x.id), onpointerleave: () => outline(chosen) },
    el("td", { class: "n" }, String(i + 1)),
    el("td", {}, el("button", { class: "link", type: "button", onclick: () => district(x.id, true) }, names[x.id]), el("small", {}, T((x.why.find((w) => w[1] > 0) || ["No single strong reason"])[0])), weight() ? el("small", {}, crowd(x.id)) : null),
    el("td", { class: "n" }, pct(x.p)), show ? el("td", { class: x.reports ? "yes" : "" }, T(x.reports ? "Yes" : "No")) : null,
    el("td", { class: "do" }, yes, " ", swap));
  const more = el("tr", { class: "more", hidden: true }, el("td"), el("td", { colspan: show ? 4 : 3 }, form, msg));
  const open = () => { more.hidden = form.hidden && msg.hidden; row.className = more.hidden ? "" : "open"; };
  const done = log.find((d) => d.week === weekBox.value && d.district === x.id && !d.reason.startsWith(BY));
  mark(done && done.action);
  if (done) say(done.action === "accept" ? T("Accepted. Saved to the log.") : T("Replaced with {d}. Saved to the log.", { d: names[done.replacement] }));
  return [row, more];
}

// --------------------------------------------------------------------- season
function season() {
  const box = $("#season"), W = box.clientWidth, show = $("#reveal").checked, weeks = site.weeks.filter((w) => w.week.startsWith(year)).map((w) => ({ ...w, planned: planned(w) }));
  if (!W || !rows.length) return;
  const full = Math.max(...[...yearBox.options].map((o) => site.weeks.filter((w) => w.week.startsWith(o.value)).length));
  const gap = W / full, bar = Math.min(36, gap - 3), rtl = lang === "ur", X = (i) => (rtl ? W - (i + 0.5) * gap : (i + 0.5) * gap);
  const parts = [["planned", T("Districts the forecast would help"), "var(--brown)"], ...(show ? [["flooded", T("Districts with a reported flood"), "var(--blue)"]] : [])];
  const max = Math.max(...weeks.flatMap((w) => parts.map((p) => w[p[0]])), 1), tall = (v) => (show ? 90 : 46) * v / max;   // one scale for both rows
  let H = 0;
  const base = parts.map(([key]) => (H += 44 + tall(Math.max(...weeks.map((w) => w[key])))) - 6);
  H += 32;
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, style: `height:${H}px`, role: "img", "aria-label": parts.map((p) => p[1]).join(", ") });
  parts.forEach(([key, label, fill], j) => {
    const y = base[j], top = j ? base[j - 1] + 26 : 14;
    s.append(svg("text", { x: rtl ? W : 0, y: top, "text-anchor": "start", class: "label" }, label), svg("line", { x1: 0, x2: W, y1: y + 0.5, y2: y + 0.5, stroke: "#8c8c8c" }));
    weeks.forEach((w, i) => {
      const h = tall(w[key]), now = w.week === weekBox.value;
      s.append(svg("rect", { x: X(i) - bar / 2, y: y - h, width: bar, height: h, fill, opacity: now ? 1 : 0.5 }), svg("text", { x: X(i), y: y - h - 4, "text-anchor": "middle", class: now ? "now" : "soft" }, w[key]));
    });
  });
  let month = "";
  weeks.forEach((w, i) => {
    const [f, d] = date(w.week, 0, { month: "long" }), m = f.format(d), now = w.week === weekBox.value;
    s.append(svg("text", { x: X(i), y: H - 16, "text-anchor": "middle", class: now ? "now" : "soft" }, d.getDate()));
    if (m !== month && (i || d.getDate() < 25)) s.append(svg("text", { x: X(i), y: H, "text-anchor": "middle", class: "soft" }, m));
    month = m;
    const hot = svg("rect", { x: X(i) - gap / 2, y: 18, width: gap, height: H - 18, class: "hot" });
    hot.addEventListener("pointermove", (e) => tip(e, span(w.week), ...parts.map((p) => `${p[1]}: ${w[p[0]]}`)));
    hot.addEventListener("pointerleave", untip);
    hot.addEventListener("click", () => { weekBox.value = w.week; loadWeek(); });
    s.append(hot);
  });
  if (weeks.length < full - 2) s.append(svg("text", { x: X(weeks.length - 0.3), y: base[parts.length - 1] - 8, class: "soft", "text-anchor": "start" }, T("Flood records end here")));
  box.replaceChildren(s);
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
  outline(chosen);
  const x = byId[id], box = $("#district"), rank = ranked().findIndex((r) => r.id === id) + 1, biggest = Math.max(...x.why.map((w) => Math.abs(w[1])), 0.01);
  box.replaceChildren(
    el("h2", {}, place(id)),
    el("p", {}, T("Ranked {r} of {n} this week. Estimated chance of a reported flood in the {h} days: {p}.", { r: rank, n: rows.length, h: site.horizon, p: pct(x.p) })),
    el("div", { class: "facts" },
      el("div", {}, el("h3", {}, T("What the forecast sees")), el("table", {}, el("tbody", {}, ...[
        [T("Rain forecast, 5 days"), mm(x.rain5)], [T("5-day rain against normal"), x.rain5x == null ? T("no data") : T("{v} times", { v: num(x.rain5x) })], [T("Rain forecast, 10 days"), mm(x.rain10)],
        [T("Flooded weeks per year, so far"), num(x.past)], [T("Flood reported last week"), T(x.last ? "Yes" : "No")],
        ...(site.new ? [[T("People living here"), crowd(id)]] : []),
        ...(model() === "new" ? [[T("Rivers flow in from"), (site.new.upstream[id] || []).map((i) => names[i]).join(lang === "ur" ? "، " : ", ") || T("no other district")]] : []),
      ].map(([a, b]) => el("tr", {}, el("td", {}, a), el("td", { class: "n" }, b)))))),
      el("div", {}, el("h3", {}, T("What moved this score")), el("table", {}, el("tbody", {}, ...x.why.map(([t, v]) => el("tr", {}, el("td", {}, T(t)),
        el("td", { style: "width:74px" }, el("span", { class: v > 0 ? "push" : "push down", style: `width:${Math.max(3, 64 * Math.abs(v) / biggest)}px` })), el("td", { class: "n" }, T(v > 0 ? "raises" : "lowers"))))))),
      el("div", {}, el("h3", {}, T("River forecast at the largest river point")), x.river ? river(x.river) : el("p", { class: "muted" }, T("No river point in this district.")))),
    whatif(id));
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
    s.append(svg("line", { x1: L, x2: W - R, y1: Y(v), y2: Y(v), stroke: "var(--hair)" }), svg("text", { x: L - 6, y: Y(v) + 4, "text-anchor": "end" }, (+v.toPrecision(6)).toLocaleString("en")));
  }
  [0, 5, last].forEach((d) => s.append(svg("text", { x: X(d), y: H - 14, "text-anchor": "middle" }, d === 0 ? T("today") : T("day {d}", { d }))));
  for (const [v, t] of [[r.flood, "2-year flood"], [r.severe, "20-year flood"]]) {
    if (v > max) continue;
    s.append(svg("line", { x1: L, x2: W - R, y1: Y(v), y2: Y(v), stroke: "var(--bad)", "stroke-dasharray": "5 3" }), svg("text", { x: W - R + 6, y: Y(v) + 4 }, lang === "ur" ? `\u2067${T(t)}\u2069` : t));
  }
  const pts = r.lead.map((d, i) => [d, r.flow[i]]).filter((p) => p[1] != null);
  s.append(svg("path", { d: `M${X(pts[0][0])} ${Y(0)}` + pts.map(([d, v]) => `L${X(d)} ${Y(v)}`).join("") + `V${Y(0)}Z`, fill: "var(--blue)", opacity: 0.12 }));
  s.append(svg("polyline", { points: pts.map(([d, v]) => `${X(d)},${Y(v)}`).join(" "), fill: "none", stroke: "var(--blue)", "stroke-width": 2, "stroke-linejoin": "round" }));
  const hair = svg("line", { y1: TOP, y2: H - B, stroke: "var(--soft)", visibility: "hidden" }), dot = svg("circle", { r: 4.5, fill: "var(--blue)", stroke: "#fff", "stroke-width": 2, visibility: "hidden" });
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
  if (!server) return el("div", { class: "whatif" }, el("h3", {}, T("What if the forecast changed?")), el("p", { class: "muted" }, T("This works in the version you run on your own computer.")));
  const out = el("p", { role: "status" }, T("Move a slider to see the rank change."));
  let timer, no = 0;
  const run = () => {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const mine = ++no;
      try {
        const r = await fetch("api/whatif", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ week: $("#week").value, district: id, rain: +rain.value, river: +riv.value, model: model(), people: weight() }) });
        if (mine !== no) return;
        if (!r.ok) throw 0;
        const a = await r.json();
        out.textContent = T("Rank {a} becomes {b}. Chance {p} becomes {q}.", { a: a.before.rank, b: a.after.rank, p: pct(a.before.p), q: pct(a.after.p) });
      } catch { if (mine === no) out.textContent = T("The change could not be worked out. Check that the website is still running."); }
    }, 200);
  };
  const slider = (label) => {
    const say = (v) => (+v === 1 ? T("as issued") : T("{v} times", { v })), v = el("output", {}, say(1)), i = el("input", { type: "range", min: 0, max: 5, step: 0.25, value: 1 });
    i.addEventListener("input", () => { v.textContent = say(i.value); run(); });
    return [i, el("label", {}, `${label}: `, v, i)];
  };
  const [rain, a] = slider(T("Rain forecast")), [riv, b] = slider(T("River forecast"));
  return el("div", { class: "whatif" }, el("h3", {}, T("What if the forecast changed?")), el("div", { class: "facts" }, a, b, el("div", {}, out, el("p", { class: "muted" }, model() === "new" ? T("Only this district changes. Its neighbours stay as forecast.") + " " : "", T("For exploration only. This is not a forecast.")))));
}

// --------------------------------------------------------------- duty officer
const BY = "Duty officer: ";                          // marks decisions about its proposals in the log
const shiftBox = $("#shift");
let shifts = null;
const withNames = (text, from) => text.replace(/\{([^{}]+)\}/g, (_, id) => from[id] || id);

function fillShifts() {
  const at = shiftBox.value;
  shiftBox.replaceChildren(...shifts.map((s) => el("option", { value: s.week }, span(s.week, { year: "numeric" }))));
  shiftBox.value = at || shifts.findLast((s) => s.swaps.length)?.week || shifts.at(-1).week;      // open on a week with a proposal
}
async function drawOfficer() {
  if (!shifts) {
    const r = await fetch("data/officer.json");
    if (!r.ok) { $("#swaps").textContent = T("This week could not be loaded. Restart the website and try again."); return; }
    shifts = (await r.json()).weeks;
  }
  fillShifts();
  drawShift();
}
function drawShift() {
  const s = shifts.find((x) => x.week === shiftBox.value), show = $("#reported").checked;
  $("#before").disabled = shiftBox.selectedIndex === 0;
  $("#after").disabled = shiftBox.selectedIndex === shifts.length - 1;
  $("#swaps").replaceChildren(...(s.swaps.length ? s.swaps.map((w) => proposal(s, w, show)) : [el("p", {}, s.accepted ? T("No change. It would keep the list as it is.") : T("Nothing. Its drafts failed the checks, so the list stays as it was."))]));
  $("#steps").replaceChildren(...s.steps.map((x) => el("li", x.problem ? { class: "error" } : {}, did(x))));
  const flood = (id) => (show ? el("td", { class: s.facts[id].flooded ? "yes" : "" }, T(s.facts[id].flooded ? "Yes" : "No")) : null);
  $("#eight").replaceChildren(el("thead", {}, el("tr", {}, el("th", { class: "n" }, T("No.")), el("th", {}, T("District")), el("th", { class: "n" }, T("Chance")), el("th", { class: "n" }, T("River against flood level")),
    el("th", { class: "n" }, T("Rain, 5 days (mm)")), el("th", { class: "n" }, T("5-day rain against normal")), el("th", {}, T("Flood reported last week")), show ? el("th", {}, T("Flood?")) : null)),
  el("tbody", {}, ...[...s.list, ...s.next].map((id, i) => { const f = s.facts[id];
    return el("tr", { class: i === s.list.length ? "cut" : "" }, el("td", { class: "n" }, String(i + 1)), el("td", {}, names[id]), el("td", { class: "n" }, pct(f.p)), el("td", { class: "n" }, f.river == null ? T("no data") : ltr(f.river + "%")),
      el("td", { class: "n" }, num(f.rain5)), el("td", { class: "n" }, f.rain5x == null ? T("no data") : T("{v} times", { v: num(f.rain5x) })), el("td", {}, T(f.last ? "Yes" : "No")), flood(id)); })));
}
function did(x) {
  if (x.problem === "unreadable") return T("Its answer was cut off, so it was asked again.");
  if (x.tool === "submit") return !x.problem ? T("Handed in its proposal. The program's checks found no mistake.") : x.problem === "numbers" ? T("Handed in a draft. It was sent back, because a number or comparison was wrong.") : T("Handed in a draft. It was sent back, because it broke a rule.");
  if (x.problem || !x.tool) return T("Used a tool wrongly and was told so.");
  if (x.tool === "upstream_of") return T("Checked which rivers flow into {d}.", { d: names[x.district] });
  return { river: T("Searched outside the list for the highest rivers."), rain: T("Searched outside the list for unusual rain."), chance: T("Searched outside the list for the highest chance.") }[x.measure];
}
function proposal(s, w, show) {
  const said = el("p", { role: "status", class: "muted" }), of = (id) => { const f = s.facts[id]; return show ? ` (${T(f.flooded ? "flood reported" : "no flood reported")})` : ""; };
  const send = (action) => async () => {
    try {
      const base = { week: s.week, slots: s.list.length, district: w.remove, action };
      await save(action === "override" ? { ...base, replacement: w.add, reason: (BY + withNames(w.reason, english)).slice(0, 500) } : { ...base, reason: BY + "proposal turned down" });
      mark();
    } catch (err) { said.textContent = err.message; said.className = "error"; }
  };
  const use = el("button", { type: "button", onclick: send("override") }, T("Use this swap")), keep = el("button", { type: "button", onclick: send("accept") }, T("Keep the list"));
  const mark = () => {
    const d = log.find((x) => x.week === s.week && x.district === w.remove && x.reason.startsWith(BY));
    use.setAttribute("aria-pressed", !!d && d.action === "override"); keep.setAttribute("aria-pressed", !!d && d.action === "accept");
    said.className = "muted"; said.textContent = d ? T("Saved to the log.") : "";
  };
  mark();
  return el("div", { class: "swap" }, el("h3", {}, T("Help {b} instead of {a}", { a: names[w.remove] + of(w.remove), b: names[w.add] + of(w.add) })), el("p", { lang: "en", dir: "ltr" }, withNames(w.reason, english)), el("p", {}, use, " ", keep), said);
}
shiftBox.addEventListener("change", drawShift);
$("#reported").addEventListener("change", drawShift);
$("#before").addEventListener("click", () => { shiftBox.selectedIndex--; drawShift(); });
$("#after").addEventListener("click", () => { shiftBox.selectedIndex++; drawShift(); });

// ----------------------------------------------------------------- other pages
async function drawLog() {
  const all = log = await getDecisions();
  $("#lognote").textContent = all.length ? T(server ? "Saved decisions: {n}." : "Saved decisions: {n}, kept in this browser only.", { n: all.length }) : T("No decisions yet. Accept or replace a district on the weekly desk.");
  $("#csv").disabled = !all.length;
  $("#logtable").replaceChildren(...(all.length ? [
    el("thead", {}, el("tr", {}, ...["Saved", "Week", "Suggested", "Decision", "Sent to", "Reason"].map((t) => el("th", {}, T(t))))),
    el("tbody", {}, ...all.map((d) => el("tr", {}, ...[d.time.replace("T", " "), d.week, names[d.district] || d.district, T(d.action === "accept" ? "Accepted" : "Replaced"), names[d.replacement || d.district] || "", d.reason].map((t) => el("td", {}, t)))))] : []));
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
  const r = site.results || {}, minus = (t) => String(t).replace(/(^|[\s(])-(?=\d)/g, "$1−");
  $("#results").replaceChildren(
    ...(lang === "ur" ? [el("p", { lang: "ur", dir: "rtl" }, T("This page is in English."))] : []),
    el("h1", {}, r.headline || "Results"), el("p", { class: "muted" }, r.title || ""),
    el("div", { class: "story" }, el("div", {}, ...(r.intro || []).map((t) => el("p", {}, t)),
      ...(r.tables || []).flatMap((t) => [el("h2", {}, t.title), t.lead ? el("p", {}, t.lead) : null, t.bars ? whiskers(t.bars) : null,
        el("div", { class: "scroll" }, el("table", {}, el("thead", {}, el("tr", {}, ...t.head.map((h) => el("th", {}, h)))), el("tbody", {}, ...t.rows.map((q) => el("tr", {}, ...q.map((c) => el("td", {}, minus(c)))))))),
        t.note ? el("p", { class: "muted", style: "margin-top:8px" }, minus(t.note)) : null].filter(Boolean))),
    el("aside", {}, ...(r.sections || []).flatMap((s) => [el("h2", {}, s.title), ...s.items.map((t) => el("p", {}, t))]))));
}
// A dot for the result and a line for its 95% interval.
function whiskers(data) {
  const max = Math.max(...data.map((d) => d.high), 0.01) * 1.04, at = (v) => `${100 * v / max}%`, step = max > 0.3 ? 0.1 : max > 0.12 ? 0.05 : 0.02;
  const ticks = Array.from({ length: Math.floor(max / step) + 1 }, (_, i) => i * step);
  return el("div", { class: "whisk", "aria-hidden": "true" }, ...data.map((d) => el("div", { class: d.name.startsWith("LightGBM") ? "ours" : "",
    onpointermove: (e) => tip(e, d.name, `${(d.value * 100).toFixed(1)}%, 95% interval ${(d.low * 100).toFixed(1)} to ${(d.high * 100).toFixed(1)}`), onpointerleave: untip },
  el("span", {}, d.name), el("div", { class: "track" }, el("span", { class: "line", style: `left:${at(d.low)};width:${at(d.high - d.low)}` }), el("span", { class: "dot", style: `left:${at(d.value)}` })), el("b", {}, (d.value * 100).toFixed(1) + "%"))),
  el("div", { class: "axis" }, el("span"), el("div", { class: "track" }, ...ticks.map((t) => el("span", { style: `left:${at(t)}` }, Math.round(t * 100) + "%"))), el("b")));
}

// ------------------------------------------------------------------- language
const fill = () => weekBox.replaceChildren(...site.weeks.filter((w) => w.week.startsWith(year)).map((w) => el("option", { value: w.week }, span(w.week))));
function setLang(to) {
  lang = to;
  document.documentElement.lang = to;
  document.documentElement.dir = to === "ur" ? "rtl" : "ltr";
  document.querySelectorAll("[data-t]").forEach((n) => { n.textContent = T(n.dataset.t); });
  document.querySelectorAll("[data-label]").forEach((n) => n.setAttribute("aria-label", T(n.dataset.label)));
  $("#lang").textContent = to === "ur" ? "English" : "اردو";
  $("#lang").lang = to === "ur" ? "en" : "ur";
  const local = (name) => (to === "ur" && UR_PLACES[name]) || name;
  site.districts.forEach((d) => {
    english[d.id] = d.name; names[d.id] = local(d.name); provinces[d.id] = local(d.province);
    document.getElementById(d.id).setAttribute("aria-label", names[d.id]);
  });
  $("#key").replaceChildren(el("p", {}, T("Estimated chance of a reported flood")),
    ...LEVELS.map((l, i) => el("div", { class: i === LEVELS.length - 1 ? "last" : "" }, el("i", { style: `background:var(${l[1]})` }), ltr(T(l[2])))),
    el("div", { class: "other" }, el("i", { class: "no" }, "1"), T("suggested, by rank")), el("div", { class: "other", id: "floodkey", hidden: true }, el("i", { class: "flood" }), T("flood reported")));
  const at = weekBox.value;
  fill();
  if (at) weekBox.value = at;
  drawResults();
}
$("#lang").addEventListener("click", () => {
  const to = lang === "ur" ? "en" : "ur";
  localStorage.setItem("sailabdesk-lang", to);
  setLang(to);
  rows.forEach((x) => { x.province = provinces[x.id]; });
  draw();
  if (!$("#log").hidden) drawLog();
  if (!$("#officer").hidden) drawOfficer();
});

// ---------------------------------------------------------------------- start
function show(page) {
  for (const id of ["desk", "officer", "log", "results"]) $("#" + id).hidden = id !== page;
  document.querySelectorAll("nav button").forEach((b) => (b.dataset.page === page ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current")));
  if (page === "log") drawLog();
  if (page === "officer") drawOfficer();
  if (page === "desk") draw();
  scrollTo(0, 0);
}
$(".brand").addEventListener("click", (e) => { e.preventDefault(); show("desk"); });
document.querySelectorAll("nav button").forEach((b) => b.addEventListener("click", () => show(b.dataset.page)));

(async function start() {
  const r = await fetch("data/site.json");
  if (!r.ok) { $("#summary").textContent = T("The website data could not be loaded. Run scripts/run_all.py, then reload."); return; }
  site = await r.json();
  document.querySelector("[data-page=officer]").hidden = !site.officer;
  const shapes = svg("g");
  for (const d of site.districts) {
    paths[d.id] = d.path;
    const p = svg("path", { d: d.path, id: d.id, class: "area", tabindex: 0, role: "button" });
    const on = (e) => { if (byId[d.id]) tip(e, place(d.id), T("{p} chance", { p: pct(byId[d.id].p) }), T("Rain, 5 days: {v}", { v: mm(byId[d.id].rain5) })); outline(d.id); }, off = () => { untip(); outline(chosen); };
    p.addEventListener("pointermove", on); p.addEventListener("focus", on); p.addEventListener("pointerleave", off); p.addEventListener("blur", off);
    p.addEventListener("click", () => district(d.id, true));
    p.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); district(d.id, true); } });
    shapes.append(p);
  }
  $("#map").append(svg("g", { class: "under" }), shapes, svg("g", { class: "over" }));
  const years = [...new Set(site.weeks.map((w) => w.week.slice(0, 4)))];
  yearBox.append(...years.map((y) => el("option", {}, y)));
  yearBox.value = year = years[years.length - 1];
  setLang(localStorage.getItem("sailabdesk-lang") === "ur" ? "ur" : "en");
  weekBox.selectedIndex = weekBox.options.length - 1;     // open on the latest week
  $("#slots").value = site.slots;
  yearBox.addEventListener("change", () => { const at = weekBox.selectedIndex; year = yearBox.value; fill(); weekBox.selectedIndex = Math.min(at, weekBox.options.length - 1); loadWeek(); });
  weekBox.addEventListener("change", loadWeek);
  $("#slots").addEventListener("change", () => { $("#slots").value = slots(); draw(); });
  $("#reveal").addEventListener("change", draw);
  $("#aim").addEventListener("input", () => { aim = +$("#aim").value; draw(); });
  $("#model").addEventListener("change", () => { wanted = $("#model").value; draw(); });
  $("#find").addEventListener("input", table);
  const step = (n) => { weekBox.selectedIndex += n; loadWeek(); };
  $("#prev").addEventListener("click", () => step(-1));
  $("#next").addEventListener("click", () => step(1));
  log = await getDecisions();
  await loadWeek();
  let was = innerWidth;
  addEventListener("resize", () => { if (innerWidth !== was) { was = innerWidth; map(ranked().slice(0, slots()), $("#reveal").checked); outline(chosen); season(); } });
})();
