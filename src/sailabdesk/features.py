"""District-week features. Nothing here may use information from after decision Monday."""
import numpy as np
import pandas as pd
import shapely

from . import ingest, labels

HISTORY = ["hist_rate", "hist_rate_month", "hist_records_1y", "flooded_last_week",
           "flooded_last_4w", "log_area", "week_of_season"]
RAIN = ["rain5_mean", "rain5_max", "rain10_mean", "rain10_max", "rain5_ratio", "rain10_ratio"]
RIVER = ["river_peak_ratio2", "river_peak_ratio20", "river_top3_ratio2", "river_rise", "river_log_flow"]
GROUPS = {"history": HISTORY, "rain": RAIN, "river": RIVER}


# ------------------------------------------------------------------- history
def history(records, panel, start_year=2010):
    """Past flood reports, using only articles already published before the decision day."""
    out = []
    ids = panel.district.unique()
    for week, g in panel.groupby("week", sort=True):
        known = records[(records.published < week) & (records.start < week)
                        & (records.start >= f"{start_year}-01-01")]
        # distinct flood weeks, so one heavily reported flood does not dominate
        kw = known.assign(fw=known.start.dt.to_period("W-SUN")).drop_duplicates(["district", "fw"])
        years = max(1, week.year - start_year)
        n = kw.groupby("district").size().reindex(ids, fill_value=0)
        nm = kw[kw.start.dt.month == week.month].groupby("district").size().reindex(ids, fill_value=0)

        def recent(days):
            r = known[known.start >= week - pd.Timedelta(days=days)]
            return r.groupby("district").size().reindex(ids, fill_value=0)

        f = pd.DataFrame({"hist_rate": n / years, "hist_rate_month": nm / years,
                          "hist_records_1y": recent(365), "flooded_last_week": (recent(7) > 0).astype(int),
                          "flooded_last_4w": (recent(28) > 0).astype(int)})
        f["week"], f["district"] = week, ids
        out.append(f)
    return pd.concat(out, ignore_index=True)


# ---------------------------------------------------------------------- rain
def rain_cells(cfg, d):
    """District -> flat cell numbers in the rain window (nearest cell if none falls inside)."""
    _, _, lat, lon = ingest.rain_axes(cfg)
    xx, yy = np.meshgrid(lon, lat)
    pts = shapely.points(xx.ravel(), yy.ravel())
    tree = shapely.STRtree(pts)
    cells = {}
    for i, g in zip(d.district, d.geometry):
        c = tree.query(g, predicate="contains")
        cells[i] = c if len(c) else np.array([tree.nearest(g.representative_point())])
    return cells


def rain(cfg, d, weeks, train_years):
    cells, rows = rain_cells(cfg, d), []
    for week in weeks:
        grids = {}
        for n in (5, 10):
            p = cfg["data_dir"] / f"rain/{n:02d}_{week:%Y%m%d}.npy"
            grids[n] = np.load(p).ravel() if p.exists() else None
        for i, c in cells.items():
            r = {"week": week, "district": i}
            for n, g in grids.items():
                v = g[c] if g is not None else np.array([np.nan])
                ok = np.isfinite(v).any()
                r[f"rain{n}_mean"] = np.nanmean(v) if ok else np.nan
                r[f"rain{n}_max"] = np.nanmax(v) if ok else np.nan
            rows.append(r)
    t = pd.DataFrame(rows)
    train = t[t.week.dt.year.isin(train_years)]
    for n in (5, 10):                        # how unusual for this district; norm from training years only
        norm = train.groupby("district")[f"rain{n}_mean"].mean()
        t[f"rain{n}_ratio"] = t[f"rain{n}_mean"] / (t.district.map(norm) + 1)
    return t


# --------------------------------------------------------------------- river
def select_points(cfg, d, pts, thresholds, per_district=6):
    """The largest forecast points in each district (by 2-year flood flow)."""
    p = pts.merge(thresholds, on="gauge_id")
    tree = shapely.STRtree(d.geometry.to_numpy())
    rec, dis = tree.query(shapely.points(p.longitude, p.latitude), predicate="within")
    p = p.iloc[rec].assign(district=d.district.to_numpy()[dis])
    p = p[p["2.0"] > 0].sort_values(["district", "2.0", "gauge_id"], ascending=[True, False, True])
    return p.groupby("district").head(per_district).sort_values("row").reset_index(drop=True)


def river(cfg, points, weeks, horizon, chunk=128):
    axes = np.load(cfg["data_dir"] / "river/axes.npz")
    issue, lead = pd.DatetimeIndex(axes["issue"]), axes["lead"]
    use, first = (lead >= 1) & (lead <= horizon), int(np.argmin(lead))
    parts = []
    for k, g in points.groupby(points.row // chunk):
        a = np.load(cfg["data_dir"] / f"river/{k}.npy")
        if len(a) != len(g):
            raise RuntimeError(f"river chunk {k} was cut for a different point list")
        peak = np.nanmax(np.where(np.isfinite(a[:, :, use]), a[:, :, use], -np.inf), axis=2)
        peak = np.where(np.isfinite(peak), peak, np.nan)
        now = a[:, :, first]
        for j, (_, r) in enumerate(g.iterrows()):
            parts.append(pd.DataFrame({"week": issue, "district": r.district, "peak": peak[j],
                                       "ratio2": peak[j] / r["2.0"], "ratio20": peak[j] / max(r["20.0"], 1e-6),
                                       "rise": peak[j] / np.maximum(now[j], 0.1)}))
    t = pd.concat(parts, ignore_index=True)
    t = t[t.week.isin(weeks)]
    g = t.groupby(["week", "district"])
    f = pd.DataFrame({"river_peak_ratio2": g.ratio2.max(), "river_peak_ratio20": g.ratio20.max(),
                      "river_top3_ratio2": g.ratio2.apply(lambda s: s.nlargest(3).mean()),
                      "river_rise": np.log(g.rise.max().clip(0.1, 1000)),
                      "river_log_flow": np.log1p(g.peak.max())})
    return f.reset_index()


# --------------------------------------------------------------------- panel
def build(cfg, include_test=False):
    """Labels joined to features. Test years are left out unless explicitly unlocked."""
    years = [y for y in cfg["years"] if include_test or y not in cfg["split"]["test"]]
    weeks = ingest.decision_dates(cfg)
    weeks = weeks[weeks.year.isin(years)]
    d, rec = labels.districts(cfg), labels.flood_records(cfg)
    panel = labels.weekly_labels(rec, d.district.tolist(), weeks, cfg["horizon_days"])
    key = ["week", "district"]
    pts = select_points(cfg, d, ingest.river_points(cfg), pd.read_parquet(cfg["data_dir"] / "river_thresholds.parquet"))
    for f in (history(rec, panel), rain(cfg, d, weeks, cfg["split"]["train"]),
              river(cfg, pts, weeks, cfg["horizon_days"])):
        panel = panel.merge(f, on=key, how="left", validate="one_to_one")
    panel = panel.merge(d[["district", "name", "province", "area_km2"]], on="district", validate="many_to_one")
    panel["log_area"] = np.log(panel.area_km2)
    panel["week_of_season"] = (panel.week.dt.day_of_year - 152) // 7
    panel["flooded"] = (panel.records > 0).astype(int)
    split = {y: s for s, ys in cfg["split"].items() for y in ys}
    panel["split"] = panel.week.dt.year.map(split).fillna("unused")
    return panel.sort_values(key).reset_index(drop=True)
