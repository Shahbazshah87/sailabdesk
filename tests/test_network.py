"""Checks promised in docs/second_study.md. Skipped where PyTorch is not installed."""
import numpy as np
import pytest

torch = pytest.importorskip("torch")
from sklearn.metrics import average_precision_score  # noqa: E402

from sailabdesk import network as nw  # noqa: E402

N, WEEKS = 24, 60
SMALL = dict(hidden=16, dropout=0.1, decay=1e-3)


def _toy(shuffle=False, seed=0):
    """District i floods exactly when its upstream district i-1 has a high river."""
    rng = np.random.default_rng(seed)
    weeks = np.array([np.datetime64(f"{y}-06-04") + np.timedelta64(7 * k, "D") for y in range(2016, 2020) for k in range(15)])
    river = rng.random((WEEKS, N, 2, 11)).astype("f4") * 0.3
    high = rng.random((WEEKS, N)) < 0.15
    river[..., 0, 3:6] += high[..., None] * 1.5
    y = np.roll(high, 1, axis=1).astype(float)
    if shuffle:
        y = np.stack([rng.permutation(r) for r in y])
    up = np.roll(np.eye(N), 1, axis=0)
    fit, last = np.arange(45), np.arange(45, 60)
    data = nw.Data(weeks, rng.normal(size=(WEEKS, N, 3)), river, np.zeros((N, 2)), y, up, np.zeros((N, N)), fit)
    return data, fit, last, y


def _score(use_map, **k):
    data, fit, last, y = _toy(**k)
    net = nw.train(data, fit, SMALL, 0, use_map, epochs=40)
    return average_precision_score(y[last].ravel(), nw.predict(net, data, last, use_map).ravel())


def test_the_map_is_what_lets_it_learn_from_upstream():
    assert _score(True) > 0.9
    assert _score(False) < 0.35


def test_shuffled_labels_teach_nothing():
    assert _score(True, shuffle=True) < 0.35


def test_later_weeks_cannot_change_a_score():
    data, _, _, _ = _toy()
    net = nw.FloodNet(3, 16, 0.0, 0.1)
    before = nw.predict(net, data, np.array([20]), True)
    data.flat[22:], data.river[22:] = 9.0, 9.0               # row 21 holds week 20; everything after it changes
    assert np.array_equal(before, nw.predict(net, data, np.array([20]), True))
    data.river[21] = 9.0
    assert not np.array_equal(before, nw.predict(net, data, np.array([20]), True))


def test_memory_stops_at_the_season_break():
    data, _, _, _ = _toy()
    assert data.back[15].tolist() == [0, 0, 0, 16]           # first week of a season has no past weeks
    assert data.back[18].tolist() == [16, 17, 18, 19]


def test_reading_each_week_once_gives_the_same_answer_as_one_at_a_time():
    data, _, _, _ = _toy()
    net = nw.FloodNet(3, 16, 0.0, 0.1)
    together = nw.predict(net, data, np.arange(12, 30), True)
    single = np.concatenate([nw.predict(net, data, np.array([i]), True) for i in range(12, 30)])
    assert np.allclose(together, single, atol=1e-5)


def test_batches_use_every_week_once():
    rows = np.arange(5, 58)
    got = nw.batches(rows, np.random.default_rng(3))
    assert sorted(np.concatenate(got)) == rows.tolist() and max(map(len, got)) <= nw.BATCH


def test_one_lucky_pass_does_not_decide_when_to_stop():
    assert nw.best_pass([0.9, 0.1]) == (-1.0, 0)
    score, at = nw.best_pass([0.30, 0.10, 0.10, 0.18, 0.20, 0.19, 0.12])
    assert at == 5 and np.isclose(score, 0.19)


def test_stored_models_answer_like_the_fitted_ones(tmp_path):
    import json
    import pandas as pd
    from sailabdesk import frozen, models
    data, fit, last, y = _toy()
    nets = [nw.train(data, fit, SMALL, i, True, epochs=2) for i in range(2)]
    for i, n in enumerate(nets):
        np.savez(tmp_path / f"network_{i}.npz", **{k: v.numpy() for k, v in n.state_dict().items()})
    p = pd.DataFrame(np.random.default_rng(0).normal(size=(600, 2)), columns=["a", "b"])
    p["flooded"] = (p.a > 0).astype(int)
    m = models.Boosted(["a", "b"], models.LGB_GRID[0], bags=2).fit(p)
    for i, b in enumerate(m.ms):
        b.booster_.save_model(tmp_path / f"lightgbm_{i}.txt")
    (tmp_path / "settings.json").write_text(json.dumps({"network": {"settings": SMALL}, "lightgbm": {"inputs": ["a", "b"]}}))
    np.savez(tmp_path / "scale.npz", mean=data.scale[0], sd=data.scale[1])
    assert np.allclose(frozen.tree_scores("lightgbm", p, tmp_path), m.predict(p))
    assert np.allclose(frozen.network_scores("network", True, data, last, tmp_path), np.mean([nw.predict(n, data, last, True) for n in nets], axis=0), atol=1e-5)
    mean, sd = frozen.scale(tmp_path)
    assert np.allclose(mean, data.scale[0]) and np.allclose(sd, data.scale[1])
