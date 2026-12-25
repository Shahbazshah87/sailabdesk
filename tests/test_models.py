import subprocess

import numpy as np
import pandas as pd
import pytest

from sailabdesk import evaluate as ev, models, testlock


def _toy(n_weeks=60, n_d=30, seed=0):
    rng = np.random.default_rng(seed)
    p = pd.DataFrame(rng.normal(size=(n_weeks * n_d, len(models.FEATURES))), columns=models.FEATURES)
    p["week"] = np.repeat(pd.date_range("2016-06-06", periods=n_weeks, freq="7D"), n_d)
    p["district"] = np.tile([f"D{i:02d}" for i in range(n_d)], n_weeks)
    p["flooded"] = (rng.random(len(p)) < 1 / (1 + np.exp(3 - 2 * p.rain5_max))).astype(int)
    return p


GRID = dict(num_leaves=4, min_child_samples=20, n_estimators=60, reg_lambda=1)


def test_model_learns_a_real_signal_but_not_shuffled_labels():
    a, b = _toy(seed=1), _toy(seed=2)
    cov = lambda s: ev.coverage(ev.weekly_hits(b.flooded, ev.top_k(s, b.week, 5), b.week))
    real = cov(models.Boosted(models.FEATURES, GRID, bags=1).fit(a).predict(b))
    fake = a.assign(flooded=np.random.default_rng(3).permutation(a.flooded))
    shuffled = cov(models.Boosted(models.FEATURES, GRID, bags=1).fit(fake).predict(b))
    assert real > 0.35 and abs(shuffled - 5 / 30) < 0.08


def test_steady_list():
    w = pd.to_datetime(["2022-06-06", "2022-06-13", "2022-06-20"])
    p = pd.DataFrame({"week": np.repeat(w, 3), "district": list("ABC") * 3})
    s = np.array([.9, .5, .4,   .9, .5, .55,   .9, .1, .8])
    c = models.steady_list(p, s, 2, margin=.1).reshape(3, 3)
    assert c.tolist() == [[1, 1, 0], [1, 1, 0], [1, 0, 1]]      # small lead ignored, big lead accepted
    assert models.weekly_changes(p, c.ravel()).tolist() == [0, 1]
    free = models.steady_list(p, s, 2, margin=0)
    assert (free == ev.top_k(s, p.week, 2)).all()


def _season(year, e):
    w = pd.date_range(f"{year}-06-03", periods=len(e), freq="7D")
    return pd.DataFrame({"week": np.repeat(w, 2), "week_of_season": np.repeat(range(len(e)), 2)}), np.repeat(np.array(e) / 2, 2)


def test_season_slots_by_hand():
    p, s = _season(2024, [1, 6, 2])
    normal = pd.Series([2.0, 2.0, 2.0])
    # budget 15: 15*1/(1+4)=3, then 12*6/(6+2)=9, then the last 3
    assert models.season_slots(p, s, normal, 5)[::2].tolist() == [3, 9, 3]


def test_short_season_plans_only_for_its_own_weeks():
    p, s = _season(2026, [2, 2])
    a = models.season_slots(p, s, pd.Series([2.0, 2.0, 50.0, 50.0]), 5)[::2]
    assert a.tolist() == [5, 5]                               # nothing is saved for weeks that cannot be scored


def test_season_slots_never_look_ahead_or_overspend():
    rng = np.random.default_rng(0)
    normal = pd.Series(rng.random(18) * 9 + 1)
    for _ in range(50):
        e = rng.gamma(1, 10, 18)
        a = models.season_slots(*_season(2024, e), normal, 5)[::2]
        e2 = np.r_[e[:9], rng.gamma(1, 40, 9)]                       # a different second half
        b = models.season_slots(*_season(2024, e2), normal, 5)[::2]
        assert a.sum() <= 90 and a.min() >= 0 and (a[:9] == b[:9]).all()


def test_lock_opens_once(tmp_path):
    rec = tmp_path / "results/opened.json"
    git = lambda *a: "abc" if a[0] == "rev-parse" else ""
    testlock.open_test(rec, git)
    with pytest.raises(testlock.TestLocked):
        testlock.open_test(rec, git)


@pytest.mark.parametrize("bad", ["rev-parse", "status", "diff"])
def test_lock_refuses_untagged_dirty_or_changed_code(tmp_path, bad):
    def git(*a):
        if a[0] == bad == "rev-parse":
            raise subprocess.CalledProcessError(1, "git")
        return "something" if a[0] in (bad, "rev-parse") else ""
    with pytest.raises(testlock.TestLocked):
        testlock.open_test(tmp_path / "r.json", git)
    assert not (tmp_path / "r.json").exists()
