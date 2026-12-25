"""Write the JSON files the website reads."""
import json
import pickle

import numpy as np
import pandas as pd
import shapely

from . import features, ingest, labels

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
    "river_log_flow": "Size of forecast river flow"}


class YearlyModel:
    """Each replayed year is scored by a model that never saw that year."""

    def __init__(self, models):
        self.models = models               # year -> (model, calibrator)

    def __call__(self, p, year):
        m, cal = self.models[year]
        return cal.predict(m.predict(p))


def _svg(geo, width=1000):
    x0, y0, x1, y1 = shapely.total_bounds(geo)
    kx = np.cos(np.radians((y0 + y1) / 2))
    s = width / ((x1 - x0) * kx)
    paths = []
    for g in shapely.simplify(geo, 0.012):
        rings = []
        for poly in (g.geoms if hasattr(g, "geoms") else [g]):
            if poly.geom_type != "Polygon" or poly.is_empty:
                continue
            xy = np.asarray(poly.exterior.coords)
            pts = [f"{(x - x0) * kx * s:.1f} {(y1 - y) * s:.1f}" for x, y in xy]
            rings.append("M" + "L".join(pts) + "Z")
        paths.append("".join(rings))
    return paths, [0, 0, width, round((y1 - y0) * s)]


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
    paths, box = _svg(d.geometry.to_numpy())
    outlook = river_outlook(cfg, d)
    contrib = pd.concat([model.models[y][0].contributions(g) for y, g in panel.groupby(panel.week.dt.year)])
    weeks = []
    for week, g in panel.groupby("week"):
        p = model(g, week.year)
        why = contrib.loc[g.index]
        rows = []
        for j, (_, r) in enumerate(g.iterrows()):
            top = why.iloc[j].sort_values(key=np.abs, ascending=False).head(4)
            rows.append({"id": r.district, "p": _num(p[j], 4), "usual": bool(r.usual), "reports": int(r.records),
                         "rain5": _num(r.rain5_mean, 1), "rain10": _num(r.rain10_mean, 1),
                         "rain5x": _num(r.rain5_ratio, 2), "past": _num(r.hist_rate, 2),
                         "last": bool(r.flooded_last_week), "river": outlook(r.district, week),
                         "why": [[PLAIN[k], _num(v, 2)] for k, v in top.items()]})
        name = f"{week:%Y-%m-%d}"
        (out / f"week-{name}.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        weeks.append({"week": name, "flooded": int((g.records > 0).sum()), "planned": int(g.planned.iloc[0]),
                      "budget": int(cfg["budget"]["primary"] * panel.week[panel.week.dt.year == week.year].nunique())})
    site = {"stage": stage, "slots": cfg["budget"]["primary"], "horizon": cfg["horizon_days"], "viewBox": box,
            "districts": [{"id": i, "name": n, "province": q, "path": s}
                          for i, n, q, s in zip(d.district, d["name"], d.province, paths)],
            "weeks": weeks, "results": results}
    (out / "site.json").write_text(json.dumps(site, ensure_ascii=False), encoding="utf-8")
    with (out / "whatif.pkl").open("wb") as fh:
        pickle.dump({"panel": panel, "predict": model}, fh)
