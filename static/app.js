"use strict";
const $ = (s) => document.querySelector(s);
const SVG = "http://www.w3.org/2000/svg";
const LEVELS = [[0.02, "--q0", "under 2%"], [0.05, "--q1", "2–5%"], [0.15, "--q2", "5–15%"], [0.3, "--q3", "15–30%"], [0.5, "--q4", "30–50%"], [2, "--q5", "50% or more"]];
let site, rows = [], byId = {}, log = [], year = "", week = "", shown = false;
const names = {}, provinces = {}, english = {}, paths = {};
let chosen = null, server = true, loadNo = 0;

// Names on the map: text, longitude, latitude, and the narrowest map (in pixels) that shows it.
const PROVINCES = [["Balochistan", 65.2, 27.75, 0], ["Sindh", 68.95, 26.15, 0], ["Punjab", 72.45, 30.75, 0], ["Khyber Pakhtunkhwa", 71.35, 35.3, 520], ["Gilgit Baltistan", 74.9, 35.75, 520]];
const OUTSIDE = [["Afghanistan", [65.6, 32.6], [66.2, 33.2]], ["Iran", [60.2, 28.3], [60.4, 26.9], [61, 29.8]], ["India", [74.6, 27.2]]];
const CITIES = [["Karachi", 67.01, 24.86, 0], ["Lahore", 74.34, 31.55, 0], ["Islamabad", 73.05, 33.69, 0], ["Quetta", 67.0, 30.19, 0], ["Peshawar", 71.57, 34.01, 0], ["Multan", 71.47, 30.2, 420],
  ["Hyderabad", 68.37, 25.39, 420], ["Sukkur", 68.86, 27.7, 420], ["Gwadar", 62.33, 25.13, 420], ["Gilgit", 74.31, 35.92, 420], ["D. I. Khan", 70.9, 31.83, 520], ["Khuzdar", 66.61, 27.81, 520], ["Chitral", 71.79, 35.85, 520]];
const WATER = [["Arabian Sea", 63.6, 23.9, 0, 0], ["Indus", 70.42, 29.6, 520, -52], ["Sutlej", 72.45, 29.62, 520, -24], ["Chenab", 72.35, 31.45, 520, -47], ["Ravi", 73.1, 30.98, 620, -32]];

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
const weeksOf = (y) => site.weeks.filter((w) => w.week.startsWith(y)).map((w) => w.week);
async function go(to) {
  const mine = ++loadNo, r = await fetch(`data/week-${to}.json`);
  if (mine !== loadNo) return;                       // a newer choice was made meanwhile
  if (!r.ok) { $("#issued").textContent = T("This week could not be loaded. Restart the website and try again."); return; }
  rows = await r.json();
  week = to; year = to.slice(0, 4);
  rows.forEach((x) => { x.province = provinces[x.id]; x.old = { p: x.p, raw: x.raw, why: x.why }; });
  byId = Object.fromEntries(rows.map((x) => [x.id, x]));
  draw();
}

function modelNote() {
  const n = site.new;
  $("#modelbox").hidden = $("#aimbox").hidden = !both();
  if (!n) return;
  document.querySelectorAll("#model button").forEach((b) => b.setAttribute("aria-pressed", b.value === model()));
  $("#aim").value = aim;
  $("#modelnote").replaceChildren(...(both() ? [T(model() === "new" ? "The new model also reads the forecasts of districts upstream and next door." : "The old model reads only the district's own forecasts.")]
    : [T("The new model and the slider are off for 2025 and 2026, the test years."), " ", el("button", { type: "button", class: "link", onclick: () => go(weeksOf(String(Math.max(...n.years)))[12]) }, T("See them in {y}", { y: Math.max(...n.years) }))]));
}
// Which districts the choice of model or slider changes, for the same number of places.
function changed(top, k) {
  if (!both()) return "";
  const other = weight() ? "chance" : model() === "new" ? "old" : "new", there = order(weight() ? by(model(), 0) : by(other)).slice(0, k), list = (a, b) => a.filter((x) => !b.includes(x)).map((x) => names[x.id]).join(lang === "ur" ? "، " : ", ");
  const added = list(top, there);
  if (other === "chance") return !added ? T("Ranking by chance alone gives the same districts.") : T("Compared with ranking by chance alone, this list adds {a} and leaves out {b}.", { a: added, b: list(there, top) });
  return !added ? T("Both models choose the same districts.") : T(other === "old" ? "Compared with the old model, this list adds {a} and leaves out {b}." : "Compared with the new model, this list adds {a} and leaves out {b}.", { a: added, b: list(there, top) });
}
// Totals of both years for the chosen setting, always for the study's five slots.
function score() {
  const n = site.new, r = both() && n.reached, m = model(), other = m === "new" ? "old" : "new";
  const label = { new: "New model", old: "Old model" }, most = r && Math.max(...["new", "old"].flatMap((k) => n.reached[k].map((x) => x.districts))), wide = r && Math.max(...["new", "old"].flatMap((k) => n.reached[k].map((x) => x.people)));
  const line = (name, x, on) => [el("span", { class: on }, name), el("div", { class: on, style: `--v:${x.districts / most}` }, num(x.districts)), el("div", { class: on, style: `--v:${x.people / wide}` }, pct(x.people))];
  $("#score").replaceChildren(...(r ? [el("h3", {}, T("This setting over 2023 and 2024")), el("div", { class: "bars" }, el("span"), el("b", {}, T("Flooded districts reached, of {s}", { s: n.slots })), el("b", {}, T("People in flooded districts covered")),
    ...line(T(label[m]), r[m][aim], "on"), ...line(T(label[other]), r[other][aim], ""), ...line(T("Usual districts"), r.usual, "")), el("p", { class: "muted", style: "font-size:14px;margin-top:8px" }, T("With {k} districts a week. Promising, not proven.", { k: site.slots }))] : []));
}
// What was reported afterwards, as one box for each place on the list.
function outcome(top, k) {
  const box = $("#outcome"), b = $("#reveal");
  b.setAttribute("aria-pressed", shown); b.textContent = T(shown ? "Hide what happened" : "Show what happened");
  box.hidden = !shown;
  if (!shown) return;
  const flooded = rows.filter((x) => x.reports).length, hit = (list) => list.filter((x) => x.reports).length;
  const line = (name, list) => el("div", { class: k > 10 ? "boxes many" : "boxes" }, el("span", {}, name), el("span", { "aria-hidden": "true" }, ...[...list].sort((a, z) => !!z.reports - !!a.reports).map((x) => el("i", { class: x.reports ? "hit" : "", title: names[x.id] }))), el("b", {}, String(hit(list))));
  const other = model() === "new" ? "old" : "new";
  box.replaceChildren(el("p", { id: "summary", role: "status" }, !flooded ? T("No floods were reported that week.") : T("Floods were reported in {f} districts. This list reached {h} of {k}.", { f: flooded, h: hit(top), k })),
    ...(flooded ? [line(T("This list"), top), both() ? line(T(other === "old" ? "Old model" : "New model"), order(by(other)).slice(0, k)) : null, k === site.slots ? line(T("Usual districts"), rows.filter((x) => x.usual)) : null].filter(Boolean) : []));
}

function draw() {
  rows.forEach((x) => { const m = x[model()]; x.p = m.p; x.why = m.why; });
  modelNote();
  score();
  const k = slots(), top = ranked().slice(0, k), all = weeksOf(year), w = site.weeks.find((x) => x.week === week), use = Math.min(30, planned(w));
  $("#slots").value = k; $("#less").disabled = k === 1; $("#more").disabled = k === 30;
  const long = span(week, { year: "numeric" });
  $("#title").textContent = long.length > 18 ? span(week, { year: "numeric", month: "short" }) : long;      // one line, so the buttons stay put
  $("#issued").textContent = T("Uses only forecasts issued by Monday {d}.", { d: nice(week) });
  $("#prev").disabled = all[0] === week; $("#next").disabled = all.at(-1) === week;
  $("#years").replaceChildren(...[...new Set(site.weeks.map((x) => x.week.slice(0, 4)))].map((y) => el("button", { type: "button", "aria-pressed": String(y === year), onclick: () => { const to = weeksOf(y); go(to[Math.min(all.indexOf(week), to.length - 1)]); } }, y)));
  $("#plan").replaceChildren(T("If help can be saved for worse weeks, the forecast would use {n} of the season's {b} places this week.", { n: planned(w), b: w.budget }), ...(use > 0 && use !== k
    ? [" ", el("button", { type: "button", class: "link", onclick: () => { $("#slots").value = use; draw(); } }, T("Show {n}", { n: use }))] : []));
  $("#changed").textContent = changed(top, k);
  $("#list").replaceChildren(...top.map(item));
  outcome(top, k);
  season();
  map(top, shown);
  table();
  if (!$("#district").hidden) district(chosen);
}

// ------------------------------------------------------------------------ map
// Text and lines keep the same size on screen, so everything is redrawn when the width changes.
function map(top, show) {
  const box = $("#map"), wide = box.clientWidth, tall = box.clientHeight, [w, n, sx, sy] = site.map.proj, [, , W, H] = site.viewBox;
  if (wide < 100 || tall < 100) return;                // hidden, or in the middle of a resize
  // The country fits in the free space; the title and key stand to the left of it, over the map.
  const side = wide > 640 ? 250 : 12, gap = 18, u = Math.max(W / (wide - side - gap), H / (tall - 2 * gap)), x0 = -(side + (wide - side - gap - W / u) / 2) * u, y0 = -(tall - H / u) / 2 * u, x1 = x0 + wide * u, y1 = y0 + tall * u;
  box.setAttribute("viewBox", `${x0} ${y0} ${wide * u} ${tall * u}`);
  const X = (lon) => (lon - w) * sx, Y = (lat) => (n - lat) * sy, line = (c, x1, y1, x2, y2) => svg("line", { class: c, x1, y1, x2, y2, "stroke-width": u });
  const under = box.querySelector(".under"), over = box.querySelector(".over");

  // graticule, every four degrees
  const deg = [], grid = [], small = 10.5 * u;
  for (let lon = 40; lon <= 96; lon += 4) if (X(lon) > x0 && X(lon) < x1) { grid.push(line("grid", X(lon), y0, X(lon), y1)); if (X(lon) < x1 - 40 * u) deg.push(svg("text", { class: "deg", x: X(lon) + 3 * u, y: y1 - 5 * u, "font-size": small }, `${lon}°E`)); }
  for (let lat = 12; lat <= 48; lat += 4) if (Y(lat) > y0 && Y(lat) < y1) { grid.push(line("grid", x0, Y(lat), x1, Y(lat))); if (Y(lat) > y0 + 16 * u && Y(lat) < y1 - 24 * u) deg.push(svg("text", { class: "deg", x: x1 - 5 * u, y: Y(lat) - 3 * u, "text-anchor": "end", "font-size": small }, `${lat}°N`)); }
  under.replaceChildren(svg("path", { class: "coast", d: site.map.land, "stroke-width": 0.8 * u }), ...grid);
  box.querySelectorAll(".area").forEach((p) => { p.style.fill = colour(byId[p.id].p); p.setAttribute("stroke-width", 0.5 * u); });

  const hatch = svg("pattern", { id: "hatch", patternUnits: "userSpaceOnUse", width: 5 * u, height: 5 * u, patternTransform: "rotate(45)" });
  hatch.append(svg("rect", { width: 2.6 * u, height: 5 * u, fill: "#fff", opacity: 0.75 }), svg("rect", { x: 0.6 * u, width: 1.4 * u, height: 5 * u, fill: "var(--blue)" }));
  over.replaceChildren(hatch,
    ...(show ? rows.filter((x) => x.reports).map((x) => svg("path", { d: paths[x.id], fill: "url(#hatch)" })) : []),
    ...site.map.rivers.map((r) => svg("path", { d: r.path, class: "river", "stroke-width": (r.name === "Indus" ? 2 : 1.1) * u })),
    ...site.map.provinces.map((d) => svg("path", { d, class: "province", "stroke-width": 0.9 * u })),
    svg("path", { class: "hi", "stroke-width": 2.2 * u }), ...deg);

  document.querySelectorAll("#key .after").forEach((x) => { x.hidden = !show; });
  $("#key .before").hidden = show;

  // rank numbers first; a name is left out where it would cover one, or the title and key
  const centre = (id) => { const b = document.getElementById(id).getBBox(); return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; };
  const at = apart(top.map((x) => centre(x.id)), 23 * u), taken = at.map((c) => [c.x - 12 * u, c.y - 12 * u, c.x + 12 * u, c.y + 12 * u]);
  const frame = box.getBoundingClientRect();
  document.querySelectorAll("#title, #issued, #when button, #key > *").forEach((e) => { const r = e.getBoundingClientRect(); taken.push([x0 + (r.left - frame.left - 4) * u, y0 + (r.top - frame.top - 2) * u, x0 + (r.right - frame.left + 4) * u, y0 + (r.bottom - frame.top + 2) * u]); });
  const name = (text, c, x, y, size, anchor = "middle", more = {}) => {
    const words = (lang === "ur" && UR_PLACES[text]) || text, at = { x, y, "text-anchor": anchor, "font-size": size * u, ...more };
    const t = svg("text", { class: `${c} halo`, "stroke-width": 2.8 * u, ...at }, words);
    over.append(t);
    const b = t.getBBox(), r = [b.x, b.y, b.x + b.width, b.y + b.height];
    if (r[0] < x0 || r[2] > x1 || taken.some((q) => r[0] < q[2] && r[2] > q[0] && r[1] < q[3] && r[3] > q[1])) { t.remove(); return false; }
    taken.push(r);
    over.append(svg("text", { class: c, ...at }, words));
    return true;
  };
  for (const [t, lon, lat, min] of CITIES) {
    if (W / u < min) continue;
    const x = X(lon), y = Y(lat) + 3.5 * u;
    if (name(t, "city", x + 5 * u, y, 11, "start") || name(t, "city", x - 5 * u, y, 11, "end")) over.append(svg("circle", { cx: x, cy: Y(lat), r: 2 * u, fill: "#111" }));
  }
  for (const [t, lon, lat, min] of PROVINCES) if (W / u >= min) name(t, "name", X(lon), Y(lat), wide < 640 ? 11 : 12.5);
  for (const [t, ...spots] of OUTSIDE) spots.some(([lon, lat]) => name(t, "out", X(lon), Y(lat), 12));
  for (const [t, lon, lat, min, turn] of WATER) if (W / u >= min) name(t, "water", X(lon), Y(lat), turn ? 11 : 12, "middle", turn && lang !== "ur" ? { transform: `rotate(${turn} ${X(lon)} ${Y(lat)})` } : {});

  // scale bar
  const km = (sy / 111.2) * 100, bx = x1 - 64 * u - 2 * km, by = y1 - 26 * u;
  over.append(...[0, 1].map((i) => svg("rect", { x: bx + i * km, y: by, width: km, height: 4 * u, fill: i ? "#fff" : "#111", stroke: "#111", "stroke-width": 0.8 * u })),
    ...(km < 45 * u ? [["0", 0], ["200 km", 2]] : [["0", 0], ["100", 1], ["200 km", 2]]).map(([t, i]) => svg("text", { x: bx + i * km, y: by - 4 * u, "text-anchor": i ? "middle" : "start", "font-size": small }, t)));

  at.forEach((c) => { if (Math.hypot(c.x - c.x0, c.y - c.y0) > 6 * u) over.append(svg("line", { x1: c.x0, y1: c.y0, x2: c.x, y2: c.y, stroke: "#111", "stroke-width": 1.2 * u })); });
  at.forEach((c, i) => over.append(svg("circle", { cx: c.x, cy: c.y, r: 10.5 * u, class: !show ? "rank" : top[i].reports ? "rank hit" : "rank miss", "stroke-width": 1.6 * u }), svg("text", { x: c.x, y: c.y + 4 * u, "text-anchor": "middle", "font-size": 13 * u }, i + 1)));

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

function item(x, i) {
  const msg = el("p", { role: "status", hidden: true }), say = (text, bad) => { msg.textContent = text; msg.className = bad ? "error" : "muted"; msg.hidden = false; };
  const base = () => ({ week, slots: slots(), district: x.id });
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
  const swap = el("button", { type: "button", onclick: () => { form.hidden = !form.hidden; } }, T("Replace"));
  const mark = (a) => { yes.setAttribute("aria-pressed", a === "accept"); swap.setAttribute("aria-pressed", a === "override"); };
  const done = log.find((d) => d.week === week && d.district === x.id && !d.reason.startsWith(BY));
  mark(done && done.action);
  if (done && done.action === "override") say(T("Replaced with {d}. Saved to the log.", { d: names[done.replacement] }));
  return el("li", { onpointerenter: () => outline(x.id), onpointerleave: () => outline(chosen) },
    el("span", { class: !shown ? "no" : x.reports ? "no hit" : "no miss" }, String(i + 1)),
    el("div", {}, el("button", { class: "who", type: "button", onclick: () => open(x.id) }, names[x.id]),
      shown ? el("small", { class: x.reports ? "yes" : "" }, T(x.reports ? "Flood reported" : "No flood reported")) : el("small", {}, T((x.why.find((w) => w[1] > 0) || ["No single strong reason"])[0])),
      weight() ? el("small", {}, crowd(x.id)) : null),
    el("div", { class: "side" }, el("div", { class: "p", title: T("Estimated chance of a reported flood") }, el("i", { style: `background:${colour(x.p)}` }), pct(x.p)), el("div", { class: "do" }, yes, swap)),
    el("div", { class: "more" }, form, msg));
}

// --------------------------------------------------------------------- season
// One column for each week: a bar for the places the forecast would use, a box for the floods reported.
function season() {
  const box = $("#season"), W = box.clientWidth, weeks = site.weeks.filter((w) => w.week.startsWith(year)).map((w) => ({ ...w, planned: planned(w) }));
  if (!W || !rows.length) return;
  const full = Math.max(...Object.values(Object.groupBy(site.weeks, (w) => w.week.slice(0, 4))).map((a) => a.length)), small = W < 520, side = small ? 0 : 124, gap = (W - side) / full, bar = Math.min(34, gap - 3), rtl = lang === "ur";
  const X = (i) => (rtl ? W - side - (i + 0.5) * gap : side + (i + 0.5) * gap), at = rtl ? W : 0, H = small ? 128 : 94, up = small ? 16 : 0;
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, style: `height:${H}px`, role: "group", "aria-label": T("The {y} monsoon, week by week", { y: year }) });
  const most = Math.max(...weeks.map((w) => w.planned), 8), floods = Math.max(...weeks.map((w) => w.flooded), 1), label = (t, y) => s.append(svg("text", { x: at, y, class: "label", "text-anchor": "start", direction: rtl ? "rtl" : "ltr" }, t));
  label(T("Forecast would help"), small ? 12 : 36 + up); label(T("Floods reported"), small ? 74 : 57 + up);
  const low = 40 + up, cell = (small ? 80 : 44) + (small ? 0 : up);
  weeks.forEach((w, i) => {
    const h = 24 * w.planned / most, now = w.week === week, cls = now ? "now" : "";
    s.append(svg("rect", { x: X(i) - bar / 2, y: low - h, width: bar, height: Math.max(h, 1), fill: now ? "var(--pick)" : "var(--brown)", opacity: now ? 1 : 0.75 }), svg("text", { x: X(i), y: low - h - 3, "text-anchor": "middle", class: cls }, w.planned),
      svg("rect", { x: X(i) - bar / 2, y: cell, width: bar, height: 18, fill: shown ? "var(--blue)" : "none", "fill-opacity": 0.08 + 0.92 * Math.sqrt(w.flooded / floods), stroke: "#9fb0b4", "stroke-width": shown ? 0 : 1 }));
    if (shown) s.append(svg("text", { x: X(i), y: cell + 14, "text-anchor": "middle", style: `font-weight:700;fill:${w.flooded / floods > 0.16 ? "#fff" : "var(--ink)"}` }, w.flooded));
  });
  let month = "";
  weeks.forEach((w, i) => {
    const [f, d] = date(w.week, 0, { month: small ? "short" : "long" }), m = f.format(d), now = w.week === week;
    s.append(svg("text", { x: X(i), y: H - 16, "text-anchor": "middle", class: now ? "now" : "" }, d.getDate()));
    if (m !== month && (i || d.getDate() < 25)) s.append(svg("text", { x: X(i), y: H - 2, "text-anchor": "middle" }, m));
    month = m;
    const hot = svg("rect", { x: X(i) - gap / 2, y: 0, width: gap, height: H, class: "hot", role: "button", tabindex: 0, "aria-label": span(w.week), "aria-pressed": String(now) });
    hot.addEventListener("pointermove", (e) => tip(e, span(w.week), `${T("Districts the forecast would help")}: ${w.planned}`, shown ? `${T("Districts with a reported flood")}: ${w.flooded}` : ""));
    hot.addEventListener("pointerleave", untip);
    hot.addEventListener("click", () => go(w.week));
    hot.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(w.week); } });
    s.append(hot);
  });
  if (weeks.length < full - 2) s.append(svg("text", { x: X(weeks.length), y: cell + 13, "text-anchor": rtl ? "end" : "start" }, T("Flood records end here")));
  const focused = box.contains(document.activeElement);
  box.replaceChildren(s);
  if (focused) box.querySelector(".hot[aria-pressed=true]").focus();      // keyboard users stay where they were
}

function table() {
  const find = $("#find").value.trim().toLowerCase();
  const list = ranked().map((x, i) => [x, i + 1]).filter(([x]) => [names[x.id], english[x.id], x.province].some((t) => t.toLowerCase().includes(find)));
  $("#table").replaceChildren(
    el("thead", {}, el("tr", {}, el("th", { class: "n" }, T("Rank")), el("th", {}, T("District")), el("th", { class: "n" }, T("Chance")), el("th", { class: "n" }, T("Rain, 5 days (mm)")),
      el("th", { class: "n" }, T("River against flood level")), shown ? el("th", { class: "n" }, T("Flood reports")) : null)),
    el("tbody", {}, ...list.map(([x, n]) => el("tr", {}, el("td", { class: "n" }, String(n)), el("td", {}, el("button", { class: "link", type: "button", onclick: () => open(x.id) }, names[x.id]), el("small", {}, x.province)), el("td", { class: "n" }, pct(x.p)), el("td", { class: "n" }, num(x.rain5)),
      el("td", { class: "n" }, x.river ? Math.round(100 * Math.max(...x.river.flow.filter((f) => f != null)) / x.river.flood) + "%" : T("no data")), shown ? el("td", { class: "n" }, String(x.reports)) : null))));
}

// ------------------------------------------------------------- district detail
let view = "picks";
function panel(name) {                                 // which part of the side panel is open
  if (name !== "district") { view = name; chosen = null; outline(null); }
  for (const id of ["picks", "all", "district"]) $("#" + id).hidden = id !== name;
  document.querySelectorAll(".tabs button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.view === name));
  $("#panel").scrollTop = 0;
}
function open(id) {
  chosen = id;
  panel("district");
  district(id);
  outline(id);
  if (innerWidth <= 1000) $("#panel").scrollIntoView({ block: "start" });
}
function district(id) {
  const x = byId[id], rank = ranked().findIndex((r) => r.id === id) + 1, biggest = Math.max(...x.why.map((w) => Math.abs(w[1])), 0.01);
  $("#district").replaceChildren(
    el("button", { type: "button", onclick: () => panel(view) }, T("Back to the list")),
    el("h2", {}, place(id)),
    el("p", {}, T("Ranked {r} of {n} this week. Estimated chance of a reported flood in the {h} days: {p}.", { r: rank, n: rows.length, h: site.horizon, p: pct(x.p) })),
    shown ? el("p", { class: x.reports ? "yes" : "muted" }, T(x.reports ? "Flood reported" : "No flood reported")) : "",
    el("h3", {}, T("River forecast at the largest river point")), x.river ? river(x.river) : el("p", { class: "muted" }, T("No river point in this district.")),
    el("h3", {}, T("What moved this score")), el("table", {}, el("tbody", {}, ...x.why.map(([t, v]) => el("tr", {}, el("td", {}, T(t)),
      el("td", { style: "width:80px" }, el("span", { class: v > 0 ? "push" : "push down", style: `width:${Math.max(3, 68 * Math.abs(v) / biggest)}px` })), el("td", { class: "n" }, T(v > 0 ? "raises" : "lowers")))))),
    el("h3", {}, T("What the forecast sees")), el("table", {}, el("tbody", {}, ...[
      [T("Rain forecast, 5 days"), mm(x.rain5)], [T("5-day rain against normal"), x.rain5x == null ? T("no data") : T("{v} times", { v: num(x.rain5x) })], [T("Rain forecast, 10 days"), mm(x.rain10)],
      [T("Flooded weeks per year, so far"), num(x.past)], [T("Flood reported last week"), T(x.last ? "Yes" : "No")],
      ...(site.new ? [[T("People living here"), crowd(id)]] : []),
      ...(model() === "new" ? [[T("Rivers flow in from"), (site.new.upstream[id] || []).map((i) => names[i]).join(lang === "ur" ? "، " : ", ") || T("no other district")]] : []),
    ].map(([a, b]) => el("tr", {}, el("td", {}, a), el("td", { class: "n" }, b))))),
    whatif(id));
}

function river(r) {
  const W = 392, H = 210, L = 56, R = 92, TOP = 14, B = 34, vals = r.flow.filter((v) => v != null);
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
        const r = await fetch("api/whatif", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ week, district: id, rain: +rain.value, river: +riv.value, model: model(), people: weight() }) });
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
  return el("div", { class: "whatif" }, el("h3", {}, T("What if the forecast changed?")), a, b, out, el("p", { class: "muted" }, model() === "new" ? T("Only this district changes. Its neighbours stay as forecast.") + " " : "", T("For exploration only. This is not a forecast.")));
}

// --------------------------------------------------------------- duty officer
const BY = "Duty officer: ";                          // marks decisions about its proposals in the log
let shifts = null, shift = null, told = false;
const withNames = (text, from) => text.replace(/\{([^{}]+)\}/g, (_, id) => from[id] || id);
const kind = (s) => (s.swaps.length ? "swapped" : s.accepted ? "" : "failed");

async function drawOfficer() {
  if (!shifts) {
    const r = await fetch("data/officer.json");
    if (!r.ok) { $("#swaps").textContent = T("This week could not be loaded. Restart the website and try again."); return; }
    shifts = (await r.json()).weeks;
    shift = shifts.findLast((s) => s.swaps.length) || shifts.at(-1);      // open on a week with a proposal
  }
  drawShift();
}
function drawShift() {
  const s = shift, at = shifts.indexOf(s), to = (x) => () => { shift = x; drawShift(); };
  $("#before").disabled = !at; $("#after").disabled = at === shifts.length - 1;
  $("#before").onclick = to(shifts[at - 1]); $("#after").onclick = to(shifts[at + 1]);
  $("#reported").setAttribute("aria-pressed", told); $("#reported").textContent = T(told ? "Hide what happened" : "Show what happened");
  const means = { swapped: "Proposed a swap", "": "Kept the list", failed: "Drafts failed the checks" }, count = (k) => shifts.filter((x) => kind(x) === k).length;
  $("#shifts").replaceChildren(...[...new Set(shifts.map((x) => x.week.slice(0, 4)))].map((y) => el("div", {}, el("b", {}, y), el("div", { class: "weeks" }, ...shifts.filter((x) => x.week.startsWith(y)).map((x) =>
    el("button", { type: "button", class: kind(x), "aria-pressed": String(x === s), "aria-label": `${span(x.week, { year: "numeric" })}: ${T(means[kind(x)])}`, title: span(x.week), onclick: to(x) }))))),
    el("div", { class: "means" }, ...Object.entries(means).map(([k, t]) => el("span", {}, el("i", { class: k }), `${T(t)}: ${count(k)}`))));
  $("#shiftname").textContent = span(s.week, { year: "numeric" });
  $("#swaps").replaceChildren(...(s.swaps.length ? s.swaps.map((w) => proposal(s, w)) : [el("p", { class: "swap" }, s.accepted ? T("No change. It would keep the list as it is.") : T("Nothing. Its drafts failed the checks, so the list stays as it was."))]));
  $("#steps").replaceChildren(...s.steps.map((x) => el("li", x.problem ? { class: "error" } : {}, did(x))));
  const flood = (id) => (told ? el("td", { class: s.facts[id].flooded ? "yes" : "" }, T(s.facts[id].flooded ? "Yes" : "No")) : null);
  $("#eight").replaceChildren(el("thead", {}, el("tr", {}, el("th", { class: "n" }, T("No.")), el("th", {}, T("District")), el("th", { class: "n" }, T("Chance")), el("th", { class: "n" }, T("River against flood level")),
    el("th", { class: "n" }, T("Rain, 5 days (mm)")), el("th", { class: "n" }, T("5-day rain against normal")), el("th", { class: "n" }, T("Flood reported last week")), told ? el("th", {}, T("Flood?")) : null)),
  el("tbody", {}, ...[...s.list, ...s.next].map((id, i) => { const f = s.facts[id];
    return el("tr", { class: i === s.list.length ? "cut" : "" }, el("td", { class: "n" }, String(i + 1)), el("td", {}, names[id]), el("td", { class: "n" }, pct(f.p)), el("td", { class: "n" }, f.river == null ? T("no data") : ltr(f.river + "%")),
      el("td", { class: "n" }, num(f.rain5)), el("td", { class: "n" }, f.rain5x == null ? T("no data") : T("{v} times", { v: num(f.rain5x) })), el("td", { class: "n" }, T(f.last ? "Yes" : "No")), flood(id)); })));
}
function did(x) {
  if (x.problem === "unreadable") return T("Its answer was cut off, so it was asked again.");
  if (x.tool === "submit") return !x.problem ? T("Handed in its proposal. The program's checks found no mistake.") : x.problem === "numbers" ? T("Handed in a draft. It was sent back, because a number or comparison was wrong.") : T("Handed in a draft. It was sent back, because it broke a rule.");
  if (x.problem || !x.tool) return T("Used a tool wrongly and was told so.");
  if (x.tool === "upstream_of") return T("Checked which rivers flow into {d}.", { d: names[x.district] });
  return { river: T("Searched outside the list for the highest rivers."), rain: T("Searched outside the list for unusual rain."), chance: T("Searched outside the list for the highest chance.") }[x.measure];
}
function proposal(s, w) {
  const said = el("p", { role: "status", class: "muted" });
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
  const card = (label, id) => { const f = s.facts[id], line = (t, v) => [el("dt", {}, t), el("dd", {}, v)];
    return el("div", {}, el("small", {}, T(label)), el("strong", {}, names[id]), el("dl", {}, ...line(T("Chance"), pct(f.p)), ...line(T("River against flood level"), f.river == null ? T("no data") : ltr(f.river + "%")), ...line(T("Rain, 5 days (mm)"), num(f.rain5))),
      told ? el("p", { class: f.flooded ? "yes" : "muted" }, T(f.flooded ? "Flood reported" : "No flood reported")) : null); };
  return el("div", { class: "swap" }, el("div", { class: "duel" }, card("Take off the list", w.remove), el("span", { "aria-hidden": "true" }, lang === "ur" ? "←" : "→"), card("Put on the list", w.add)),
    el("blockquote", { lang: "en", dir: "ltr" }, withNames(w.reason, english)), el("p", {}, use, " ", keep), said);
}
$("#reported").addEventListener("click", () => { told = !told; drawShift(); });

// ----------------------------------------------------------------- other pages
async function drawLog() {
  const all = log = await getDecisions();
  $("#lognote").textContent = all.length ? T(server ? "Saved decisions: {n}." : "Saved decisions: {n}, kept in this browser only.", { n: all.length }) : T("No decisions yet. Accept or replace a district on the weekly desk.");
  $("#csv").disabled = !all.length;
  $("#logtable").replaceChildren(...(all.length ? [
    el("thead", {}, el("tr", {}, ...["Saved", "Week", "Suggested", "Decision", "Sent to", "Reason"].map((t) => el("th", {}, T(t))))),
    el("tbody", {}, ...all.map((d) => el("tr", {}, ...[d.time.replace("T", " "), d.week, names[d.district] || d.district, T(d.action === "accept" ? "Accepted" : "Replaced"), names[d.replacement || d.district] || "", d.reason].map((t, i) => el("td", i < 2 ? { class: "date" } : {}, t)))))] : []));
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
  const r = site.results || {}, minus = (t) => String(t).replace(/(^|[\s(])-(?=\d)/g, "$1−"), h = r.hero;
  const pic = (name, n, cls) => el("div", { class: cls }, el("h2", {}, name), el("p", {}, el("strong", {}, String(n)), ` of ${h.slots} places went to a flooded district`), el("div", { class: "pic", "aria-hidden": "true" }, ...Array.from({ length: h.slots }, (_, i) => el("i", { class: i < n ? "hit" : "" }))));
  const grid = (t) => el("div", { class: "scroll" }, el("table", {}, el("thead", {}, el("tr", {}, ...t.head.map((x) => el("th", {}, x)))), el("tbody", {}, ...t.rows.map((q) => el("tr", {}, ...q.map((c) => el("td", {}, minus(c))))))));
  // a table with a lead opens a new study; the first study has the page's own introduction
  const parts = [];
  for (const t of r.tables || []) { if (t.lead || !parts.length) parts.push({ title: parts.length ? t.title : "First study: does a forecast beat the usual list?", lead: parts.length ? [t.lead] : r.intro || [], tables: [] }); parts.at(-1).tables.push({ ...t, first: !!t.lead }); }
  $("#results").replaceChildren(
    el("div", { class: "band" }, el("div", {}, ...(lang === "ur" ? [el("p", { lang: "ur", dir: "rtl" }, T("This page is in English."))] : []), el("h1", {}, r.headline || "Results"),
      h ? el("div", { class: "proof" }, pic("The forecast list", h.model, "ours"), pic("The usual five districts", h.usual, "")) : null)),
    el("div", { class: "body" }, r.answers ? el("div", { class: "asks", style: "margin-top:14px" }, ...r.answers.map((a) => el("div", { class: a.say.startsWith("Yes") ? "won" : "" }, el("p", {}, a.ask), el("h2", {}, a.say), el("p", {}, a.why)))) : null,
      ...parts.map((p) => el("div", { class: "study" }, el("div", {}, el("h2", {}, p.title), ...p.lead.map((t) => el("p", {}, t))),
        el("div", {}, ...p.tables.flatMap((t) => [t.first ? null : el("h3", {}, t.title), t.bars ? whiskers(t.bars) : null, t.bars ? el("details", {}, el("summary", {}, "Show the numbers"), grid(t)) : grid(t), t.note ? el("p", { class: "note" }, minus(t.note)) : null].filter(Boolean))))),
      ...(r.sections || []).map((s) => el("div", { class: "study" }, el("div", {}, el("h2", {}, s.title)), el("div", { class: "fine" }, ...s.items.map((t) => el("p", {}, t)))))));
}
// A bar for the result and a line for its 95% interval.
function whiskers(data) {
  const max = Math.max(...data.map((d) => d.high), 0.01) * 1.04, at = (v) => `${100 * v / max}%`, step = max > 0.3 ? 0.1 : max > 0.12 ? 0.05 : 0.02;
  const ticks = Array.from({ length: Math.floor(max / step) + 1 }, (_, i) => i * step), ours = (n) => n.startsWith("LightGBM") || n.startsWith("Forecast") || n.startsWith("The officer");
  return el("div", { class: "whisk", "aria-hidden": "true" }, ...data.map((d) => el("div", { class: ours(d.name) ? "ours" : "",
    onpointermove: (e) => tip(e, d.name, `${(d.value * 100).toFixed(1)}%, interval ${(d.low * 100).toFixed(1)} to ${(d.high * 100).toFixed(1)}`), onpointerleave: untip },
  el("span", {}, d.name), el("div", { class: "track" }, el("span", { class: "bar", style: `width:${at(d.value)}` }), el("span", { class: "line", style: `left:${at(d.low)};width:${at(d.high - d.low)}` })), el("b", {}, (d.value * 100).toFixed(1) + "%"))),
  el("div", { class: "axis" }, el("span"), el("div", { class: "track" }, ...ticks.map((t) => el("span", { style: `left:${at(t)}` }, Math.round(t * 100) + "%"))), el("b")));
}

// ------------------------------------------------------------------- language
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
    el("div", { class: "strip", dir: "ltr" }, ...LEVELS.map((l) => el("span", { title: T(l[2]) }, el("i", { style: `background:var(${l[1]})` }), l[0] < 1 ? pct(l[0]) : ""))),
    el("div", { class: "other before" }, el("i", { class: "no" }, "1"), T("suggested, by rank")), el("div", { class: "other after", hidden: true }, el("i", { class: "flood" }), T("flood reported")),
    el("div", { class: "other after", hidden: true }, el("i", { class: "no hit" }, "1"), T("suggested, flood reported")), el("div", { class: "other after", hidden: true }, el("i", { class: "no miss" }, "1"), T("suggested, no flood reported")));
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
document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => panel(b.dataset.view)));

(async function start() {
  const r = await fetch("data/site.json");
  if (!r.ok) { $("#issued").textContent = T("The website data could not be loaded. Run scripts/run_all.py, then reload."); return; }
  site = await r.json();
  document.querySelector("[data-page=officer]").hidden = !site.officer;
  const shapes = svg("g");
  for (const d of site.districts) {
    paths[d.id] = d.path;
    const p = svg("path", { d: d.path, id: d.id, class: "area", tabindex: 0, role: "button" });
    const on = (e) => { if (byId[d.id]) tip(e, place(d.id), T("{p} chance", { p: pct(byId[d.id].p) }), T("Rain, 5 days: {v}", { v: mm(byId[d.id].rain5) })); outline(d.id); }, off = () => { untip(); outline(chosen); };
    p.addEventListener("pointermove", on); p.addEventListener("focus", on); p.addEventListener("pointerleave", off); p.addEventListener("blur", off);
    p.addEventListener("click", () => open(d.id));
    p.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(d.id); } });
    shapes.append(p);
  }
  $("#map").append(svg("g", { class: "under" }), shapes, svg("g", { class: "over" }));
  $("#slots").value = site.slots;
  setLang(localStorage.getItem("sailabdesk-lang") === "ur" ? "ur" : "en");
  $("#slots").addEventListener("change", draw);
  $("#less").addEventListener("click", () => { $("#slots").value = slots() - 1; draw(); });
  $("#more").addEventListener("click", () => { $("#slots").value = slots() + 1; draw(); });
  $("#reveal").addEventListener("click", () => { shown = !shown; draw(); });
  document.querySelectorAll("#model button").forEach((b) => b.addEventListener("click", () => { wanted = b.value; draw(); }));
  $("#aim").addEventListener("input", () => { aim = +$("#aim").value; draw(); });
  $("#find").addEventListener("input", table);
  const step = (n) => { const all = weeksOf(year); go(all[all.indexOf(week) + n]); };
  $("#prev").addEventListener("click", () => step(-1));
  $("#next").addEventListener("click", () => step(1));
  log = await getDecisions();
  await go(site.weeks.at(-1).week);                    // open on the latest week
  document.fonts.ready.then(draw);                     // names are placed by their width
  new ResizeObserver(() => { if (!$("#desk").hidden) { map(ranked().slice(0, slots()), shown); outline(chosen); season(); } }).observe($("#stage"));
})();
