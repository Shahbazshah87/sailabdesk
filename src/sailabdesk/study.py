"""The study: tune and check on 2016-2024, then score the test years once."""
import json

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss

from . import evaluate as ev, features, models, publish, testlock
from .config import ROOT

RESULTS = ROOT / "results"
SETS = {"all": models.FEATURES, "no_river": features.HISTORY + features.RAIN, "no_rain": features.HISTORY + features.RIVER,
        "history_only": features.HISTORY}
MARGINS = [0, 0.01, 0.02, 0.03, 0.05, 0.08, 0.12, 0.2]
MAX_LOSS, MIN_CUT = 0.02, 0.20            # H3 limits


def _hits(p, chosen, weight=None):
    return ev.weekly_hits(p.flooded, chosen, p.week, weight)


def choose_settings(panel, cfg):
    """Every choice that needs data, made on 2023 with models trained on 2016-2022."""
    tr, tu = panel[panel.split == "train"], panel[panel.split == "tune"].reset_index(drop=True)
    k, seed = cfg["budget"]["primary"], cfg["seed"]
    out = {"models": {n: models.tune(tr, tu, f, seed) for n, f in SETS.items()}}
    # give the simple baseline its better variant
    out["usual_column"] = max(("hist_rate", "hist_rate_month"), key=lambda c: ev.coverage(_hits(tu, ev.top_k(tu[c], tu.week, k, seed))))
    s = models.Boosted(SETS["all"], out["models"]["all"]["lgb"], seed).fit(tr).predict(tu)
    base = ev.coverage(_hits(tu, models.steady_list(tu, s, k, 0)))
    ok = [m for m in MARGINS if ev.coverage(_hits(tu, models.steady_list(tu, s, k, m))) >= base - MAX_LOSS / 2]
    out["margin"] = max(ok)
    return out


def fit_final(panel, settings, cfg):
    """Refit on 2016-2023 with the chosen settings; calibrate on 2024."""
    fit, cal = panel[panel.split.isin(["train", "tune"])], panel[panel.split == "calibrate"]
    out = {}
    for n, f in SETS.items():
        m = models.Boosted(f, settings["models"][n]["lgb"], cfg["seed"]).fit(fit)
        out[n] = (m, models.Platt().fit(m.predict(cal), cal.flooded))
    out["normal"] = models.normal_season(fit, out["all"][0].predict(fit))
    out["logistic"] = (models.Logistic(SETS["all"], settings["models"]["all"]["C"]).fit(fit), None)
    return out


def score_all(p, fitted, settings):
    """Method name -> ranking score."""
    s = {n: f(p) for n, f in models.SIMPLE.items()}
    s["Usual districts"] = p[settings["usual_column"]].to_numpy()
    s["Logistic regression"] = fitted["logistic"][0].predict(p)
    s["LightGBM"] = fitted["all"][0].predict(p)
    s["LightGBM, no river data"] = fitted["no_river"][0].predict(p)
    s["LightGBM, no rain data"] = fitted["no_rain"][0].predict(p)
    s["LightGBM, history only"] = fitted["history_only"][0].predict(p)
    return s


def evaluate_years(p, scores, settings, cfg, seed, normal):
    k = cfg["budget"]["primary"]
    r = {"weeks": int(p.week.nunique()), "flooded_district_weeks": int(p.flooded.sum()), "coverage": {}, "average_precision": {}}
    hits = {}
    for n, s in scores.items():
        r["average_precision"][n] = float(average_precision_score(p.flooded, s))
        for kk in [k, *cfg["budget"]["sensitivity"]]:
            h = _hits(p, ev.top_k(s, p.week, kk, seed))
            hits[n, kk] = h
            r["coverage"].setdefault(str(kk), {})[n] = ev.bootstrap(h, seed=seed)
    for kk in [k, *cfg["budget"]["sensitivity"]]:
        h = _hits(p, ev.top_k(p.flooded, p.week, kk, seed))
        r["coverage"][str(kk)]["Best possible"] = ev.bootstrap(h, seed=seed)
        r["coverage"][str(kk)]["Random"] = {"value": kk / p.district.nunique()}
    r["H1"] = ev.bootstrap(hits["LightGBM", k], hits["Usual districts", k], seed=seed)
    r["H2"] = ev.bootstrap(hits["LightGBM", k], hits["LightGBM, no river data", k], seed=seed)
    # stricter label: at least two separate reports
    strict = p.assign(flooded=(p.records >= 2).astype(int))
    r["strict_label"] = {n: ev.bootstrap(_hits(strict, ev.top_k(scores[n], p.week, k, seed)), seed=seed)
                         for n in ("Usual districts", "Highest forecast", "LightGBM")}
    r["people"] = {n: ev.bootstrap(_hits(p, ev.top_k(scores[n], p.week, k, seed), p.population), seed=seed)
                   for n in ("Usual districts", "Highest forecast", "LightGBM")}
    usual_people, model_people = (_hits(p, ev.top_k(scores[n], p.week, k, seed), p.population) for n in ("Usual districts", "LightGBM"))
    r["people_change"] = ev.bootstrap(model_people, usual_people, seed=seed)
    # H4: the same number of slots over the season, with the forecast deciding when to use them
    n = models.season_slots(p, scores["LightGBM"], normal, k)
    used = pd.Series(n, index=p.week).groupby(level=0).first()
    base = hits["Usual districts", k]
    arms = {"Usual districts, five a week": ("Usual districts", k), "LightGBM, five a week": ("LightGBM", k),
            "Usual districts, forecast timing": ("Usual districts", n), "LightGBM, forecast timing": ("LightGBM", n)}
    timed = _hits(p, ev.top_k(scores["LightGBM"], p.week, n, seed))
    rate = lambda h, slots: pd.DataFrame({"hit": h["hit"], "all": slots}, index=h.index)
    r["H4"] = {"coverage_change": ev.bootstrap(timed, base, seed=seed),
               "slots_that_hit_change": ev.bootstrap(rate(timed, used), rate(base, k), seed=seed),
               "budget": int(k * len(used)), "arms": {}, "by_week": [
                   {"week": f"{w:%Y-%m-%d}", "slots": int(used[w]), "flooded": int(base["all"][w])} for w in used.index]}
    for name, (m, kk) in arms.items():
        chosen = ev.top_k(scores[m], p.week, kk, seed)
        r["H4"]["arms"][name] = {"slots": int(chosen.sum()), **ev.bootstrap(_hits(p, chosen), seed=seed),
                                 "people": ev.coverage(_hits(p, chosen, p.population))}
    # H3: steady list, bootstrapped over weeks
    s = scores["LightGBM"]
    free, steady = (models.steady_list(p, s, k, m) for m in (0, settings["margin"]))
    cf, cs = models.weekly_changes(p, free), models.weekly_changes(p, steady)
    rng = np.random.default_rng(seed)
    d = rng.integers(0, len(cf), (10000, len(cf)))
    f, t = cf.to_numpy()[d].sum(1), cs.to_numpy()[d].sum(1)
    cut = 1 - np.divide(t, f, out=np.ones(len(f)), where=f > 0)
    lo, hi = np.percentile(cut, [2.5, 97.5])
    r["H3"] = {"margin": settings["margin"], "coverage_change": ev.bootstrap(_hits(p, steady), _hits(p, free), seed=seed),
               "fewer_changes": {"value": float(1 - cs.sum() / max(cf.sum(), 1)), "low": float(lo), "high": float(hi)},
               "changes_per_week": {"free": float(cf.mean()), "steady": float(cs.mean())}}
    # who is served: districts split by how much past news they get
    tier = pd.qcut(p.district.map(p.groupby("district").hist_rate.mean()).rank(method="first"), 3, labels=["few", "some", "many"])
    r["by_past_reports"] = {}
    for g in ("few", "some", "many"):
        q = (tier == g).to_numpy()
        r["by_past_reports"][g] = {"flooded": int(p.flooded[q].sum()), **{
            n: ev.coverage(_hits(p[q], ev.top_k(scores[n], p.week, k, seed)[q])) for n in ("Usual districts", "LightGBM")}}
    return r


def verdicts(r):
    h3, h4 = r["H3"], r["H4"]
    return {"H1": r["H1"]["low"] > 0, "H2": r["H2"]["low"] > 0,
            "H3": h3["fewer_changes"]["low"] >= MIN_CUT and h3["coverage_change"]["low"] > -MAX_LOSS,
            "H4": h4["coverage_change"]["low"] > 0 and h4["slots_that_hit_change"]["low"] > 0}


def _save(name, obj):
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")


def validate(cfg):
    """2024 scored by models fitted on 2016-2023: a clean check before the test years."""
    panel = features.build(cfg)
    settings = choose_settings(panel, cfg)
    fitted = fit_final(panel, settings, cfg)
    p24 = panel[panel.split == "calibrate"].reset_index(drop=True)
    r = evaluate_years(p24, score_all(p24, fitted, settings), settings, cfg, cfg["seed"], fitted["normal"])
    raw = fitted["all"][0].predict(p24)
    r["calibration_in_sample"] = {"brier_before": brier_score_loss(p24.flooded, raw),
                                  "brier_after": brier_score_loss(p24.flooded, fitted["all"][1].predict(raw))}
    r["settings"] = settings
    _save("validation.json", r)
    return panel, settings, fitted, r


def website_models(panel, settings, fitted, cfg):
    """2023 is replayed by a 2016-2022 model; 2024 and later by the 2016-2023 model."""
    tr, tu = panel[panel.split == "train"], panel[panel.split == "tune"]
    early = models.Boosted(SETS["all"], settings["models"]["all"]["lgb"], cfg["seed"]).fit(tr)
    cal = panel[panel.split == "calibrate"]
    m = {2023: (early, models.Platt().fit(early.predict(cal), cal.flooded))}
    # 2024 calibrated on 2023 so its own outcomes are never used
    m[2024] = (fitted["all"][0], models.Platt().fit(early.predict(tu), tu.flooded))
    return publish.YearlyModel(m | {y: fitted["all"] for y in cfg["split"]["test"]})


def make_site(cfg, panel, settings, fitted, results, stage):
    years = cfg["split"]["tune"] + cfg["split"]["calibrate"] + (cfg["split"]["test"] if stage == "test" else [])
    p = panel[panel.week.dt.year.isin(years)].reset_index(drop=True)
    p["usual"] = ev.top_k(p[settings["usual_column"]], p.week, cfg["budget"]["primary"], cfg["seed"])
    model = website_models(panel, settings, fitted, cfg)
    early = panel[panel.split == "train"]
    first = models.normal_season(early, model.models[2023][0].predict(early))     # 2023 must not see itself
    p["planned"] = 0
    for y, q in p.groupby(p.week.dt.year):
        p.loc[q.index, "planned"] = models.season_slots(q, model.models[y][0].predict(q), first if y == 2023 else fitted["normal"],
                                                        cfg["budget"]["primary"])
    publish.write(cfg, p, model, results, stage)


def test(cfg):
    """Open the test years. Runs once; see testlock."""
    panel = features.build(cfg)
    settings = json.loads((RESULTS / "validation.json").read_text(encoding="utf-8"))["settings"]
    fitted = fit_final(panel, settings, cfg)
    testlock.open_test()
    full = features.build(cfg, include_test=True)
    p = full[full.split == "test"].reset_index(drop=True)
    r = evaluate_years(p, score_all(p, fitted, settings), settings, cfg, cfg["seed"], fitted["normal"])
    r["verdicts"] = verdicts(r)
    _save("test.json", r)
    p.assign(**{f"score_{n}": s for n, s in score_all(p, fitted, settings).items()}).to_parquet(cfg["data_dir"] / "test_scores.parquet")
    return full, settings, fitted, r
