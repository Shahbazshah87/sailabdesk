"""Second study (docs/second_study.md). Every step saves its work and is skipped when already done.

  uv run python scripts/second_study.py baselines
  uv run python scripts/second_study.py network 2021 2022      # needs: uv sync --group deep
  uv run python scripts/second_study.py report
  uv run python scripts/second_study.py desk                   # the new model on the website's Weekly desk, 2023 and 2024
  uv run python scripts/second_study.py freeze                 # models for the test on August and September 2026
"""
import json
import pickle
import sys
import time

import numpy as np
import pandas as pd

from sailabdesk import config, features, flow, frozen, models, rolling
from sailabdesk.config import ROOT

cfg = config.load()
OUT = cfg["data_dir"] / "second"
OUT.mkdir(exist_ok=True)


def panel():
    f = OUT / "panel.parquet"
    if not f.exists():
        rolling.base_panel(cfg).to_parquet(f)
    return pd.read_parquet(f)


def save(name, year, p, score, **info):
    q = p[p.week.dt.year == year]
    q[["week", "district"]].assign(score=score).to_parquet(OUT / f"{name}_{year}.parquet", index=False)
    (OUT / f"{name}_{year}.json").write_text(json.dumps(info, indent=1), encoding="utf-8")


def todo(name, year):
    return not (OUT / f"{name}_{year}.json").exists()


def baselines():
    p = panel()
    sets = {"lightgbm": (p, models.FEATURES)}
    if any(todo("lightgbm_upstream", y) for y in rolling.YEARS):
        sets["lightgbm_upstream"] = (None, models.FEATURES + rolling.UPSTREAM)
    for year in rolling.YEARS:
        if todo("usual", year):
            save("usual", year, p, p[p.week.dt.year == year].hist_rate.to_numpy())
        for name, (q, feats) in sets.items():
            if todo(name, year):
                t = time.time()
                if q is None:                       # rain ratios must use this fold's fitting years before they are shared
                    q = rolling.with_upstream(rolling.rescale(p, rolling.tables(year)[0]), flow.graph(cfg))
                s, pick = rolling.lightgbm_scores(q, year, feats, cfg["seed"])
                save(name, year, p, s, settings=pick)
                print(name, year, pick, f"{time.time() - t:.0f} s", flush=True)


def once(key, work):
    """Run one piece of training, or read it back if it was done before."""
    f = OUT / "runs" / f"{key}.npz"
    if not f.exists():
        f.parent.mkdir(exist_ok=True)
        t = time.time()
        out = work()
        tmp = f.with_suffix(".tmp.npz")
        np.savez(tmp, **out)
        tmp.replace(f)
        print(time.strftime("%H:%M"), key, {k: round(float(v), 4) for k, v in out.items() if np.ndim(v) == 0}, f"{time.time() - t:.0f} s", flush=True)
    return dict(np.load(f))


def network(years):
    import torch
    from sailabdesk import network as nw
    torch.set_num_threads(2)
    p, g = panel(), flow.graph(cfg)
    ids, weeks = g["ids"].tolist(), pd.DatetimeIndex(np.sort(p.week.unique()))
    river = rolling.river_series(cfg, rolling.labels.districts(cfg), weeks, ids)
    for year in years:
        data, rows, weeks, ids = rolling.network_data(cfg, p, g, year, river)
        for name, use_map in (("network", True), ("network_no_map", False)):
            if not todo(name, year):
                continue

            def tune(s):
                epochs, ap = nw.train(data, rows["early"], s, cfg["seed"], use_map, check=rows["last"])
                return {"epochs": epochs, "average_precision": ap}

            def fit(s, epochs, i):
                net = nw.train(data, rows["fit"], s, cfg["seed"] + i, use_map, epochs)
                return {"logit": nw.predict(net, data, rows["score"], use_map), "numbers": sum(w.numel() for w in net.parameters())}

            tried = [{"settings": s} | {k: v.item() for k, v in once(f"{name}_{year}_try{i}", lambda: tune(s)).items()} for i, s in enumerate(nw.SETTINGS)]
            best = max(tried, key=lambda t: t["average_precision"])
            runs = [once(f"{name}_{year}_fit{i}", lambda: fit(best["settings"], best["epochs"], i)) for i in range(5)]
            s = pd.DataFrame(np.mean([r["logit"] for r in runs], axis=0), index=weeks[rows["score"]], columns=ids).stack()
            q = p[p.week.dt.year == year]
            save(name, year, p, s.loc[pd.MultiIndex.from_arrays([q.week, q.district])].to_numpy(), **best, tried=tried, numbers=int(runs[0]["numbers"]))
            print("DONE", name, year, best, flush=True)


NAMES = {"usual": "Usual districts", "lightgbm": "LightGBM", "lightgbm_upstream": "LightGBM with upstream inputs",
         "network": "Flood network", "network_no_map": "Flood network without the map"}


def report():
    from sklearn.metrics import average_precision_score
    p = panel()
    p = p[p.week.dt.year.isin(rolling.YEARS)].reset_index(drop=True)
    scores = {}
    for name, label in NAMES.items():
        files = [OUT / f"{name}_{y}.parquet" for y in rolling.YEARS]
        if all(f.exists() for f in files):
            s = pd.concat(map(pd.read_parquet, files))
            scores[label] = p.merge(s, on=["week", "district"], validate="one_to_one").score.to_numpy()
    if {"Flood network", "LightGBM"} <= set(scores):
        q = np.clip(scores["LightGBM"], 1e-6, 1 - 1e-6)
        scores["Average of both"] = (np.log(q / (1 - q)) + scores["Flood network"]) / 2
    r = rolling.compare(p, scores, cfg)
    r["average_precision"] = {n: float(average_precision_score(p.flooded, s)) for n, s in scores.items()}
    r["settings"] = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted(OUT.glob("*_20*.json"))}
    (ROOT / "results/second_study.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    for n, c in r["coverage"].items():
        print(f"{n:32} {100 * c['value']:5.1f}%  {100 * c['low']:.1f} to {100 * c['high']:.1f}   ", {y: round(100 * v, 1) for y, v in r["by_year"].get(n, {}).items()})
    print({k: r[k] for k in ("D1", "D2", "D3") if k in r})


def desk():
    """Prepare the model with upstream inputs for the Weekly desk in 2023 and 2024. No new scoring."""
    from sailabdesk.publish import YearlyModel
    p, g = panel(), flow.graph(cfg)
    saved = lambda y: (json.loads((OUT / f"lightgbm_upstream_{y}.json").read_text(encoding="utf-8"))["settings"], pd.read_parquet(OUT / f"lightgbm_upstream_{y}.parquet"))
    q, fitted, why = rolling.desk(cfg, p, g, saved)
    ids, up = list(g["ids"]), np.asarray(g["up"])
    upstream = {d: [ids[j] for j in np.argsort(-up[i])[:3] if up[i, j] > 0] for i, d in enumerate(ids)}
    with (OUT / "desk.pkl").open("wb") as fh:
        pickle.dump({"panel": q, "predict": YearlyModel(fitted), "why": why, "upstream": upstream}, fh)
    print("the same scores as the study;", q.week.nunique(), "weeks ready for the website")


def freeze():
    """Fit every model on 2016-2024, with settings chosen on 2024, and store them in the repository."""
    import torch
    from sailabdesk import network as nw
    torch.set_num_threads(2)
    out, seed = frozen.FOLDER, cfg["seed"]
    if (out / "settings.json").exists():
        raise SystemExit("The models are already frozen.")
    out.mkdir(exist_ok=True)
    p, g, info = panel(), flow.graph(cfg), {}
    fit, last = rolling.tables(2025)                  # every year before the test years
    q = rolling.with_upstream(rolling.rescale(p, fit), g)
    y = q.week.dt.year
    for name, feats in (("lightgbm", models.FEATURES), ("lightgbm_upstream", models.FEATURES + rolling.UPSTREAM)):
        pick = models.tune(q[y != last], q[y == last], feats, seed, boosted_only=True)["lgb"]
        for i, m in enumerate(models.Boosted(feats, pick, seed).fit(q).ms):
            m.booster_.save_model(out / f"{name}_{i}.txt")
        info[name] = {"settings": pick, "inputs": feats}
        print(time.strftime("%H:%M"), name, pick, flush=True)
    data, rows, weeks, ids = rolling.network_data(cfg, p, g, 2025)
    np.savez(out / "scale.npz", mean=data.scale[0], sd=data.scale[1])
    for name, use_map in frozen.NETS.values():
        def tune(s):
            epochs, ap = nw.train(data, rows["early"], s, seed, use_map, check=rows["last"])
            return {"epochs": epochs, "average_precision": ap}

        def weights(s, epochs, i):
            return {k: v.numpy() for k, v in nw.train(data, rows["fit"], s, seed + i, use_map, epochs).state_dict().items()}

        tried = [{"settings": s} | {k: v.item() for k, v in once(f"frozen_{name}_try{i}", lambda: tune(s)).items()} for i, s in enumerate(nw.SETTINGS)]
        best = max(tried, key=lambda t: t["average_precision"])
        for i in range(5):
            np.savez(out / f"{name}_{i}.npz", **once(f"frozen_{name}_fit{i}", lambda: weights(best["settings"], best["epochs"], i)))
        info[name] = best | {"tried": tried}
    normal = q.groupby("district")[["rain5_mean", "rain10_mean"]].mean().round(4)
    info |= {"fitted_on": fit, "chosen_on": last, "districts": ids, "normal_rain": normal.to_dict("index")}
    (out / "settings.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    print("FROZEN", flush=True)


if __name__ == "__main__":
    step, rest = sys.argv[1], [int(a) for a in sys.argv[2:]]
    {"baselines": baselines, "report": report, "freeze": freeze, "desk": desk, "network": lambda: network(rest or rolling.YEARS)}[step]()
