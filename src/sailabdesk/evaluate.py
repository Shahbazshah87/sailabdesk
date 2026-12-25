"""Coverage under a fixed number of district slots, with week-level bootstrap."""
import numpy as np
import pandas as pd


def top_k(score, week, k, seed=0):
    """True for the k highest scores in each week; ties are broken by a seeded shuffle.

    `k` is one number, or one per row when the number of slots changes by week.
    """
    rng = np.random.default_rng(seed)
    t = pd.DataFrame({"week": np.asarray(week), "score": np.asarray(score, float),
                      "tie": rng.random(len(score))})
    if t.score.isna().any():
        raise ValueError("scores contain missing values")
    order = t.sort_values(["week", "score", "tie"], ascending=[True, False, False])
    rank = order.groupby("week").cumcount().reindex(t.index)
    return rank.to_numpy() < np.asarray(k)


def weekly_hits(flooded, chosen, week, weight=None):
    """Per week: flooded (weight) covered by the slots, and flooded (weight) in total."""
    w = np.ones(len(flooded)) if weight is None else np.asarray(weight, float)
    f = np.asarray(flooded, bool)
    t = pd.DataFrame({"week": np.asarray(week), "hit": w * (f & np.asarray(chosen, bool)), "all": w * f})
    return t.groupby("week")[["hit", "all"]].sum()


def coverage(hits):
    return float(hits["hit"].sum() / hits["all"].sum()) if hits["all"].sum() else float("nan")


def bootstrap(hits_a, hits_b=None, n=10000, seed=0, level=0.95):
    """Coverage of A (or A minus B, paired) with an interval (95% by default), resampling whole weeks."""
    rng = np.random.default_rng(seed)
    if hits_b is not None and not hits_a.index.equals(hits_b.index):
        raise ValueError("paired comparison needs identical weeks")
    draw = rng.integers(0, len(hits_a), (n, len(hits_a)))

    def stat(h):
        total = h["all"].to_numpy()[draw].sum(1)
        hit = h["hit"].to_numpy()[draw].sum(1)
        return np.divide(hit, total, out=np.full(n, np.nan), where=total > 0)

    point, dist = coverage(hits_a), stat(hits_a)
    if hits_b is not None:
        point, dist = point - coverage(hits_b), dist - stat(hits_b)
    lo, hi = np.nanpercentile(dist, [50 * (1 - level), 50 * (1 + level)])
    return {"value": point, "low": float(lo), "high": float(hi)}
