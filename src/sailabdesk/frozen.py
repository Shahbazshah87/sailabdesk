"""The models kept for the single test on 27 July to 28 September 2026 (docs/second_study.md).

They were fitted on 2016-2024 and are stored in `frozen/`. Nothing here fits or changes them.
"""
import json

import lightgbm as lgb
import numpy as np

from .config import ROOT

FOLDER = ROOT / "frozen"
TREES = {"LightGBM": "lightgbm", "LightGBM with upstream inputs": "lightgbm_upstream"}
NETS = {"Flood network": ("network", True), "Flood network without the map": ("network_no_map", False)}


def settings(folder=FOLDER):
    return json.loads((folder / "settings.json").read_text(encoding="utf-8"))


def scale(folder=FOLDER):
    """Average and spread of the network's inputs in the fitting years."""
    s = np.load(folder / "scale.npz")
    return s["mean"], s["sd"]


def tree_scores(name, p, folder=FOLDER):
    models = [lgb.Booster(model_file=str(f)) for f in sorted(folder.glob(f"{name}_[0-9].txt"))]
    return np.mean([m.predict(p[settings(folder)[name]["inputs"]]) for m in models], axis=0)


def network_scores(name, use_map, data, rows, folder=FOLDER):
    """Log-odds, [week, district], averaged over the five random starts."""
    import torch
    from . import network as nw
    s, out = settings(folder)[name]["settings"], []
    for f in sorted(folder.glob(f"{name}_[0-9].npz")):
        net = nw.FloodNet(data.flat.shape[-1] - 1, s["hidden"], s["dropout"], 0.5)
        net.load_state_dict({k: torch.as_tensor(v) for k, v in np.load(f).items()})
        out.append(nw.predict(net, data, rows, use_map))
    return np.mean(out, axis=0)
