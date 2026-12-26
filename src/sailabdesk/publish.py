"""Write the JSON files the website reads."""
import json
import pickle

import numpy as np
import pandas as pd
import shapely

from . import evaluate as ev, features, ingest, labels, people

PLAIN = {
    "hist_rate": "Flooded often in past years", "hist_rate_month": "Often floods in this month",
    "hist_records_1y": "Many flood reports in the last year", "flooded_last_week": "Flooding reported last week",
    "flooded_last_4w": "Flooding reported in the last 4 weeks", "log_area": "Size of the district",
    "week_of_season": "Time in the monsoon season", "rain5_mean": "Rain forecast, next 5 days (average)",
    "rain5_max": "Rain forecast, next 5 days (wettest spot)", "rain10_mean": "Rain forecast, next 10 days (average)",
    "rain10_max": "Rain forecast, next 10 days (wettest spot)", "rain5_ratio": "5-day rain compared with normal",
    "rain10_ratio": "10-day rain compared with normal", "river_peak_ratio2": "River forecast against flood level",
    "river_peak_ratio20": "River forecast against severe flood level",
    "river_top3_ratio2": "Several rivers high together", "river_rise": "River forecast to rise quickly",
    "river_log_flow": "Size of forecast river flow",
    "up_rain": "Rain forecast in districts upstream", "up_river": "River forecast in districts upstream",
    "near_rain": "Rain forecast in districts next door", "near_river": "River forecast in districts next door"}


def reasons(contrib):
    """The four inputs that moved a score most, in plain words."""
    return [[PLAIN[k], _num(v, 2)] for k, v in contrib.sort_values(key=np.abs, ascending=False).head(4).items()]


class YearlyModel:
    """Each replayed year is scored by a model that never saw that year."""

    def __init__(self, models):
        self.models = models               # year -> (model, calibrator)

    def __call__(self, p, year):
        m, cal = self.models[year]
        return cal.predict(m.predict(p))

    def raw(self, p, year):
        """The score before it is adjusted to a chance; this is what is multiplied by people."""
        return self.models[year][0].predict(p)


RIVERS = {"Indus", "Jhelum", "Chenab", "Ravi", "Sutlej"}


def basemap(cfg, width=1000):
    """District shapes, province borders and rivers as SVG paths. `proj` turns a
    longitude and latitude into map units: x = (lon - w) * sx, y = (n - lat) * sy."""
    d = labels.districts(cfg)
    geo = d.geometry.to_numpy()
    w, south, e, n = shapely.total_bounds(geo)
    sy = width / ((e - w) * np.cos(np.radians((south + n) / 2)))
    sx, height = width / (e - w), round((n - south) * sy)

    def path(g):
        out = []
        for part in shapely.get_parts(g):
            if part.geom_type == "Polygon":
                rings = [part.exterior]
            elif part.geom_type == "LineString":
                rings = [part]
            else:
                continue
            for ring in rings:
                xy = shapely.get_coordinates(ring)
                pts = [f"{(x - w) * sx:.1f} {(n - y) * sy:.1f}" for x, y in xy]
                if len(pts) > 1:
                    out.append("M" + "L".join(pts) + ("Z" if part.geom_type == "Polygon" else ""))
        return "".join(out)

    # closing by 1 km removes hairline gaps between neighbouring districts
    provinces = [shapely.union_all(shapely.buffer(g.geometry.to_numpy(), 0.01)).buffer(-0.01) for _, g in d.groupby("province")]
    frame = shapely.box(w - 24, south - 14, e + 24, n + 12)              # wide enough for a map that fills the screen
    feats = json.loads(ingest.river_lines(cfg).read_text(encoding="utf-8"))["features"]
    rivers = {}
    for f in feats:
        name = f["properties"]["name"]
        if name in RIVERS:
            line = shapely.intersection(shapely.geometry.shape(f["geometry"]), frame)
            rivers[name] = rivers.get(name, "") + path(shapely.simplify(line, 0.01))
    # land without country borders, so the map takes no position on any of them
    coast = [shapely.intersection(shapely.make_valid(shapely.geometry.shape(f["geometry"])), frame) for f in json.loads(ingest.land(cfg).read_text(encoding="utf-8"))["features"]]
    coast = [g for c in coast for g in shapely.get_parts(shapely.simplify(c, 0.02)) if g.geom_type == "Polygon" and g.area > 0.01]
    return {"viewBox": [0, 0, width, height],
            "districts": [{"id": i, "name": nm, "province": q, "path": path(s)}
                          for i, nm, q, s in zip(d.district, d["name"], d.province, shapely.simplify(geo, 0.012))],
            "map": {"proj": [round(float(v), 5) for v in (w, n, sx, sy)],
                    "land": path(shapely.MultiPolygon(coast)),
                    "provinces": [path(shapely.simplify(p, 0.012)) for p in provinces],
                    "rivers": [{"name": k, "path": v} for k, v in rivers.items()]}}


def _num(v, nd=3):
    return None if v is None or not np.isfinite(v) else round(float(v), nd)


def river_outlook(cfg, d):
    """For each district, the forecast at its largest river point on every decision day."""
    pts = features.select_points(cfg, d, ingest.river_points(cfg),
                                 pd.read_parquet(cfg["data_dir"] / "river_thresholds.parquet"))
    axes = np.load(cfg["data_dir"] / "river/axes.npz")
    issue = {pd.Timestamp(t): i for i, t in enumerate(axes["issue"])}
    main = pts.loc[pts.groupby("district")["2.0"].idxmax()].set_index("district")
    blocks = {k: (np.load(cfg["data_dir"] / f"river/{k}.npy", mmap_mode="r"), g.row.to_numpy())
              for k, g in pts.groupby(pts.row // 128)}

    def get(district, week):
        if district not in main.index or week not in issue:
            return None
        r = main.loc[district]
        a, rows = blocks[r.row // 128]
        flow = a[int(np.flatnonzero(rows == r.row)[0]), issue[week]]
        return {"lead": axes["lead"].tolist(), "flow": [_num(v, 1) for v in flow],
                "flood": _num(r["2.0"], 1), "severe": _num(r["20.0"], 1)}
    return get


def write(cfg, panel, model, results, stage):
    """`panel` holds only the weeks to replay, with a `usual` flag for the simple
    baseline list and `planned` slots from the season budget."""
    out = cfg["data_dir"] / "site"
    out.mkdir(exist_ok=True)
    for old in out.glob("week-*.json"):
        old.unlink()
    d = labels.districts(cfg)
    outlook = river_outlook(cfg, d)
    contrib = pd.concat([model.models[y][0].contributions(g) for y, g in panel.groupby(panel.week.dt.year)])
    weeks = []
    for week, g in panel.groupby("week"):
        p = model(g, week.year)
        why = contrib.loc[g.index]
        rows = []
        for j, (_, r) in enumerate(g.iterrows()):
            rows.append({"id": r.district, "p": _num(p[j], 4), "usual": bool(r.usual), "reports": int(r.records),
                         "rain5": _num(r.rain5_mean, 1), "rain10": _num(r.rain10_mean, 1),
                         "rain5x": _num(r.rain5_ratio, 2), "past": _num(r.hist_rate, 2),
                         "last": bool(r.flooded_last_week), "river": outlook(r.district, week),
                         "why": reasons(why.iloc[j])})
        name = f"{week:%Y-%m-%d}"
        (out / f"week-{name}.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        weeks.append({"week": name, "flooded": int((g.records > 0).sum()), "planned": int(g.planned.iloc[0]),
                      "budget": int(cfg["budget"]["primary"] * panel.week[panel.week.dt.year == week.year].nunique())})
    site = {"stage": stage, "slots": cfg["budget"]["primary"], "horizon": cfg["horizon_days"],
            **basemap(cfg), "weeks": weeks, "results": results, **officer_page(cfg)}
    (out / "site.json").write_text(json.dumps(site, ensure_ascii=False), encoding="utf-8")
    with (out / "whatif.pkl").open("wb") as fh:
        pickle.dump({"panel": panel, "predict": model}, fh)
    add_new_model(cfg)


def officer(cfg, years):
    """Write officer.json: every saved shift, with districts in place of the code numbers the model saw."""
    from .officer import CODE
    t = pd.read_parquet(cfg["data_dir"] / "officer/facts.parquet")
    weeks = []
    for f in sorted((cfg["data_dir"] / "officer").glob("shift_*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        if int(r["week"][:4]) not in years:
            continue
        at, q = r["codes"], t[t.week == r["week"]].set_index("district")
        text = lambda s: CODE.sub(lambda m: "{%s}" % at.get(m[0], m[0]), str(s))
        steps = []
        for s in r["steps"]:
            a, wrong = s.get("input") or {}, s.get("problem")
            step = {"tool": s["tool"]}
            if s["tool"] == "upstream_of":
                step["district"] = at.get(a.get("district"))
            elif s["tool"] == "find_outside":
                step["measure"] = a.get("measure")
            if isinstance(wrong, list):                    # a draft that failed the checks
                step["problem"] = "numbers" if all("do not match" in w or "false comparison" in w for w in wrong) else "rule"
            elif wrong:
                step["problem"] = "unreadable" if wrong == "unreadable" else "tool"
            steps.append(step)
        facts = {d: {"p": round(x.chance) / 100, "river": _num(x.river, 0), "rain5": _num(x.rain5, 0), "rain5x": _num(x.rain_ratio, 1), "last": bool(x.last_week), "flooded": bool(x.flooded)}
                 for d, x in q.loc[sorted(set(at.values()))].iterrows()}
        weeks.append({"week": r["week"], "list": r["given"], "next": r["eight"][len(r["given"]):], "steps": steps, "facts": facts, "accepted": r["accepted"],
                      "swaps": [{"remove": at[s["remove"]], "add": at[s["add"]], "reason": text(s.get("reason", ""))} for s in r["swaps"]], "floods": int(q.flooded.sum())})
    (cfg["data_dir"] / "site/officer.json").write_text(json.dumps({"weeks": weeks}, ensure_ascii=False), encoding="utf-8")
    return len(weeks)


def officer_page(cfg):
    """Write the duty officer's scored weeks for the website, if they were run on this computer."""
    from .rolling import YEARS
    return {"officer": (cfg["data_dir"] / "officer/facts.parquet").exists() and officer(cfg, YEARS) > 0}


def add_new_model(cfg):
    """Put the model with upstream inputs beside the old one, in the years the second study scored.

    Reads what `scripts/second_study.py desk` stored. The test years keep the old model only.
    """
    f, out = cfg["data_dir"] / "second/desk.pkl", cfg["data_dir"] / "site"
    if not f.exists():
        return False
    with f.open("rb") as fh:                          # written by our own pipeline
        d = pickle.load(fh)
    p, k, seed = d["panel"], cfg["budget"]["primary"], cfg["seed"]
    with (out / "whatif.pkl").open("rb") as fh:
        before = pickle.load(fh)
    site = json.loads((out / "site.json").read_text(encoding="utf-8"))
    at, lists = {w["week"]: w for w in site["weeks"]}, []
    for week, q in p.groupby("week"):
        name = f"{week:%Y-%m-%d}"
        file, score = out / f"week-{name}.json", dict(zip(q.district, zip(d["predict"](q, week.year), d["predict"].raw(q, week.year), q.index)))
        b = before["panel"][before["panel"].week == week]
        raw = dict(zip(b.district, before["predict"].raw(b, week.year)))
        count = dict(zip(q.district, q.population))
        rows = json.loads(file.read_text(encoding="utf-8"))
        for r in rows:
            s, z, i = score[r["id"]]
            r["raw"] = _num(raw[r["id"]], 6)
            r["new"] = {"p": _num(s, 4), "raw": _num(z, 6), "why": reasons(d["why"].loc[i])}
            lists.append({"week": week, "id": r["id"], "flooded": int(r["reports"] > 0), "people": count[r["id"]], "old": r["p"], "new": r["new"]["p"],
                          "old_raw": r["raw"], "new_raw": r["new"]["raw"], "usual": float(r["usual"])})
        file.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        at[name]["planned_new"] = int(q.planned.iloc[0])
    t = pd.DataFrame(lists)
    hits = {n: ev.weekly_hits(t.flooded, ev.top_k(t[n], t.week, k, seed), t.week) for n in ("new", "old", "usual")}

    def reached(score):                               # the same order as in the browser: best first, then by id
        top = t.assign(s=score).sort_values(["week", "s", "id"], ascending=[True, False, True]).groupby("week").head(k)
        top = top[top.flooded == 1]
        return {"districts": len(top), "people": _num(top.people.sum() / (t.people * t.flooded).sum(), 4)}
    steps = {n: [reached(t[n] if w == 0 else people.ranking(t[f"{n}_raw"], t.people, w)) for w in people.STEPS] for n in ("new", "old")}
    site["new"] = {"years": sorted({w.year for w in p.week}), "slots": k * t.week.nunique(), "hits": {n: int(h.hit.sum()) for n, h in hits.items()},
                   "change": ev.bootstrap(hits["new"], hits["old"], seed=seed), "upstream": d["upstream"],
                   "weights": people.STEPS, "reached": steps | {"usual": reached(t.usual)}, "people": {i: int(n) for i, n in t.drop_duplicates("id").set_index("id").people.items()}}
    (out / "site.json").write_text(json.dumps(site, ensure_ascii=False), encoding="utf-8")
    with (out / "whatif_new.pkl").open("wb") as fh:
        pickle.dump({"panel": p, "predict": d["predict"]}, fh)
    return True
