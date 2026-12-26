"""Second study: score 2021-2024 one year at a time with models that saw only earlier years.

Rules: docs/second_study.md. The 2025-2026 test years are never loaded here.
"""
import numpy as np
import pandas as pd

from . import evaluate as ev, features, flow, ingest, labels, models

YEARS = [2021, 2022, 2023, 2024]
ALL = [2016, 2017, 2018, 2019, *YEARS]          # 2020 has no archived rain forecast
SHARED = features.RAIN + features.RIVER          # inputs worth hearing about from other districts


def base_panel(cfg):
    p = features.build(cfg)                      # leaves the test years out
    p = p[p.week.dt.year.isin(ALL)].reset_index(drop=True)
    if p.week.dt.year.max() > 2024:
        raise RuntimeError("test years must not be used in the second study")
    return p


def rescale(p, fit_years):
    """Rain compared with normal, where normal comes from the fitting years only."""
    p = p.copy()
    fit = p[p.week.dt.year.isin(fit_years)]
    for n in (5, 10):
        p[f"rain{n}_ratio"] = p[f"rain{n}_mean"] / (p.district.map(fit.groupby("district")[f"rain{n}_mean"].mean()) + 1)
    return p


def with_upstream(p, g):
    """Add each input's average over upstream districts and over touching ones."""
    ids, out = pd.Index(g["ids"]), []
    for week, q in p.groupby("week"):
        x = q.set_index("district").reindex(ids)[SHARED].to_numpy(float)
        ok, x0 = np.isfinite(x), np.nan_to_num(x)
        cols = {}
        for name, w in (("up", g["up"]), ("near", g["near"])):
            total = w @ ok
            cols |= {f"{name}_{c}": v for c, v in zip(SHARED, np.where(total > 0, (w @ x0) / np.maximum(total, 1e-9), np.nan).T)}
        out.append(pd.DataFrame(cols).assign(district=ids, week=week))
    return p.merge(pd.concat(out), on=["week", "district"], validate="one_to_one")


UPSTREAM = [f"{n}_{c}" for n in ("up", "near") for c in SHARED]


def tables(year):
    """Fitting years, and the last of them, on which settings are chosen."""
    before = [y for y in ALL if y < year]
    return before, before[-1]


def lightgbm_scores(p, year, feats, seed):
    fit, last = tables(year)
    p = rescale(p, fit)
    y = p.week.dt.year
    pick = models.tune(p[y.isin(fit) & (y != last)], p[y == last], feats, seed, boosted_only=True)["lgb"]
    m = models.Boosted(feats, pick, seed).fit(p[y.isin(fit)])
    return m.predict(p[y == year]), pick


DESK = [2023, 2024]                              # years in which the website offers the model with upstream inputs


def desk(cfg, p, g, saved):
    """The model with upstream inputs, ready for the website: panel, yearly models, reasons and season plan.

    `saved(year)` gives (settings, scores) of the study. The models are fitted again to explain their
    scores, and must give the same scores. Chances are adjusted as for the old model on the website
    (study.website_models): each of the two years on the other one. The order never changes.
    """
    feats, k, fitted, parts, why = models.FEATURES + UPSTREAM, cfg["budget"]["primary"], {}, [], []
    for year in DESK:
        fit, _ = tables(year)
        q = with_upstream(rescale(p, fit), g)
        old, now = q[q.week.dt.year.isin(fit)], q[q.week.dt.year == year].reset_index(drop=True)
        settings, scores = saved(year)
        m = models.Boosted(feats, settings, cfg["seed"]).fit(old)
        s = m.predict(now)
        if not np.allclose(s, scores.set_index(["week", "district"]).score.loc[pd.MultiIndex.from_frame(now[["week", "district"]])], atol=1e-9):
            raise RuntimeError(f"the model for {year} no longer gives the scores of the study")
        if year == DESK[0]:
            early, first, seen = m, now, q[q.week.dt.year == DESK[1]]
        else:
            seen = first
        fitted[year] = (m, models.Platt().fit(early.predict(seen), seen.flooded))
        now["planned"] = models.season_slots(now, s, models.normal_season(old, m.predict(old)), k)
        c = m.contributions(now)
        for name in ("up", "near"):                  # one line per kind of input is enough for a reader
            for kind, cols in (("rain", features.RAIN), ("river", features.RIVER)):
                cols = [f"{name}_{x}" for x in cols]
                c[f"{name}_{kind}"] = c[cols].sum(axis=1)
                c = c.drop(columns=cols)
        parts.append(now)
        why.append(c)
    return pd.concat(parts, ignore_index=True), fitted, pd.concat(why, ignore_index=True)


# --------------------------------------------------------------- network inputs
def river_series(cfg, d, weeks, ids, per_district=6):
    """Daily forecast flow over two-year flood flow, as log(1 + ratio): [week, district, point, day]."""
    pts = features.select_points(cfg, d, ingest.river_points(cfg), pd.read_parquet(cfg["data_dir"] / "river_thresholds.parquet"), per_district)
    axes = np.load(cfg["data_dir"] / "river/axes.npz")
    issue = {t: i for i, t in enumerate(pd.DatetimeIndex(axes["issue"]))}
    at, have = {i: k for k, i in enumerate(ids)}, np.array([issue.get(w, -1) for w in weeks])
    x = np.full((len(weeks), len(ids), per_district, len(axes["lead"])), np.nan, "f4")
    size = np.full((len(ids), per_district), np.nan, "f4")
    pts["slot"] = pts.groupby("district")["2.0"].rank(ascending=False, method="first").astype(int) - 1
    for k, g in pts.groupby(pts.row // 128):
        a = np.load(cfg["data_dir"] / f"river/{k}.npy", mmap_mode="r")
        for j, r in enumerate(g.itertuples()):
            flood = max(g["2.0"].iloc[j], features.MIN_FLOOD_FLOW)
            v = np.where((have >= 0)[:, None], np.asarray(a[j])[have], np.nan)
            x[:, at[r.district], r.slot] = np.log1p(np.maximum(v, 0) / flood)
            size[at[r.district], r.slot] = (np.log(flood) - 5) / 2
    return x, size


def cube(p, weeks, ids, cols):
    """[week, district, input], with long-tailed inputs on a log scale."""
    x = np.stack([p.pivot(index="week", columns="district", values=c).reindex(index=weeks, columns=ids).to_numpy(float) for c in cols], -1)
    for j, c in enumerate(cols):
        if c not in ("log_area", "week_of_season", "river_rise"):
            x[..., j] = np.log1p(np.maximum(x[..., j], 0))
    return x


def network_data(cfg, p, g, year, river=None):
    from . import network
    fit, last = tables(year)
    p, weeks, ids = rescale(p, fit), np.sort(p.week.unique()), g["ids"].tolist()
    x, size = river if river is not None else river_series(cfg, labels.districts(cfg), pd.DatetimeIndex(weeks), ids)
    y = p.pivot(index="week", columns="district", values="flooded").reindex(index=weeks, columns=ids).to_numpy(float)
    yr = pd.DatetimeIndex(weeks).year
    rows = {"early": np.flatnonzero(yr.isin(fit) & (yr != last)), "last": np.flatnonzero(yr == last),
            "fit": np.flatnonzero(yr.isin(fit)), "score": np.flatnonzero(yr == year)}
    data = network.Data(weeks.astype("datetime64[D]"), cube(p, weeks, ids, models.FEATURES), x, size, y, g["up"], g["near"], rows["fit"])
    return data, rows, weeks, ids


# --------------------------------------------------------------------- scoring
def compare(p, scores, cfg):
    """Coverage of every method over the four years, and the three questions."""
    k, seed = cfg["budget"]["primary"], cfg["seed"]
    hits = {n: ev.weekly_hits(p.flooded, ev.top_k(s, p.week, k, seed), p.week) for n, s in scores.items()}
    r = {"weeks": int(p.week.nunique()), "flooded_district_weeks": int(p.flooded.sum()),
         "coverage": {n: ev.bootstrap(h, seed=seed) for n, h in hits.items()},
         "by_year": {n: {int(y): ev.coverage(h[h.index.year == y]) for y in YEARS} for n, h in hits.items()},
         "slots": {str(kk): {n: ev.coverage(ev.weekly_hits(p.flooded, ev.top_k(s, p.week, kk, seed), p.week)) for n, s in scores.items()}
                   for kk in cfg["budget"]["sensitivity"]},
         "people": {n: ev.coverage(ev.weekly_hits(p.flooded, ev.top_k(s, p.week, k, seed), p.week, p.population)) for n, s in scores.items()}}
    r["coverage"]["Best possible"] = ev.bootstrap(ev.weekly_hits(p.flooded, ev.top_k(p.flooded, p.week, k, seed), p.week), seed=seed)
    for q, a, b in (("D1", "Flood network", "LightGBM"), ("D2", "Flood network", "Flood network without the map"), ("D3", "Average of both", "LightGBM")):
        if a in hits and b in hits:
            r[q] = ev.bootstrap(hits[a], hits[b], seed=seed, level=1 - 0.05 / 3) | {"interval_95": ev.bootstrap(hits[a], hits[b], seed=seed)}
            r[q]["supported"] = r[q]["low"] > 0
    up = "LightGBM with upstream inputs"                # no verdict: this was not one of the three questions
    r["without_verdict"] = {f"{up} minus {b}": ev.bootstrap(hits[up], hits[b], seed=seed) for b in ("LightGBM", "Flood network", "Usual districts") if up in hits and b in hits}
    return r
