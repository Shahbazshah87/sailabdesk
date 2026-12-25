"""Five ways to rank districts, from no learning to LightGBM."""
import itertools

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .features import GROUPS, HISTORY, RAIN, RIVER

FEATURES = HISTORY + RAIN + RIVER
C_GRID = [0.0001, 0.0003, 0.001, 0.003, 0.03, 0.3, 3]
LGB_GRID = [dict(num_leaves=l, min_child_samples=m, n_estimators=n, reg_lambda=r)
            for l, m, n, r in itertools.product([4, 8, 16], [40, 120], [100, 250], [1, 20])]


# ------------------------------------------------------- rankings without learning
def usual_districts(p):
    """Always the districts with the most past flood weeks."""
    return p.hist_rate.to_numpy()


def last_week(p):
    """Districts flooded last week first, then the usual ones."""
    return (p.flooded_last_week * 100 + p.hist_rate).to_numpy()


def top_forecast(p):
    """Average of within-week ranks of forecast rain and forecast river level."""
    g = p.groupby("week")
    r = [g[c].rank(pct=True).fillna(0.5) for c in ("rain5_max", "river_peak_ratio2")]
    return ((r[0] + r[1]) / 2).to_numpy()


SIMPLE = {"Usual districts": usual_districts, "Last week's floods": last_week, "Highest forecast": top_forecast}


# ----------------------------------------------------------------------- learned
class Logistic:
    def __init__(self, features, C):
        self.features = features
        self.m = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler(),
                               LogisticRegression(alpha=1 / C, max_iter=3000))

    def _x(self, p):
        x = p[self.features].astype(float).copy()
        for c in x.columns:                       # long right tails
            if x[c].min(skipna=True) >= 0 and c not in ("log_area", "week_of_season"):
                x[c] = np.log1p(x[c])
        return x

    def fit(self, p):
        self.m.fit(self._x(p), p.flooded)
        return self

    def predict(self, p):
        return self.m.predict_proba(self._x(p))[:, 1]


class Boosted:
    def __init__(self, features, params, seed=0, bags=5):
        self.features, self.params, self.seed, self.bags = features, params, seed, bags

    def fit(self, p):
        self.ms = [lgb.LGBMClassifier(**self.params, learning_rate=0.04, subsample=0.8, subsample_freq=1,
                                      colsample_bytree=0.7, random_state=self.seed + i, n_jobs=2,
                                      deterministic=True, force_row_wise=True, verbose=-1)
                   .fit(p[self.features], p.flooded) for i in range(self.bags)]
        return self

    def predict(self, p):
        return np.mean([m.predict_proba(p[self.features])[:, 1] for m in self.ms], axis=0)

    def contributions(self, p):
        """Per-feature push on the log-odds, averaged over the bagged models."""
        c = np.mean([m.predict_proba(p[self.features], pred_contrib=True) for m in self.ms], axis=0)
        return pd.DataFrame(c[:, :-1], columns=self.features, index=p.index)


def tune(train, valid, features, seed, boosted_only=False):
    """Pick settings by average precision on the tuning year."""
    ap = lambda m: average_precision_score(valid.flooded, m.predict(valid))
    c = None if boosted_only else max(C_GRID, key=lambda C: ap(Logistic(features, C).fit(train)))
    g = max(LGB_GRID, key=lambda q: ap(Boosted(features, q, seed, bags=1).fit(train)))
    return {"C": c, "lgb": g}


class Platt:
    """Turns raw scores into probabilities, fitted on the calibration year only."""

    @staticmethod
    def _z(s):
        s = np.clip(s, 1e-6, 1 - 1e-6)
        return np.log(s / (1 - s)).reshape(-1, 1)

    def fit(self, score, y):
        self.m = LogisticRegression(alpha=1e-6).fit(self._z(score), y)
        return self

    def predict(self, score):
        return self.m.predict_proba(self._z(score))[:, 1]


# --------------------------------------------------------------- steady list rule
def steady_list(p, score, k, margin):
    """Keep last week's list unless a newcomer beats a listed district by `margin`.

    The list restarts each season. Returns a boolean choice per row.
    """
    t = pd.DataFrame({"week": p.week.to_numpy(), "district": p.district.to_numpy(), "s": score})
    chosen = np.zeros(len(t), bool)
    current, year = None, None
    for week, g in t.groupby("week", sort=True):
        s = g.set_index("district").s.sort_values(ascending=False, kind="stable")
        if current is None or week.year != year:
            current, year = list(s.index[:k]), week.year
        else:
            for new in s.index:
                if new in current:
                    continue
                worst = min(current, key=lambda i: s[i])
                if s[new] - s[worst] <= margin:
                    break
                current[current.index(worst)] = new
        chosen[g.index[g.district.isin(current)]] = True
    return chosen


def weekly_changes(p, chosen):
    """New districts entering the list each week, within a season."""
    out, prev, year = {}, None, None
    t = pd.DataFrame({"week": p.week.to_numpy(), "district": p.district.to_numpy(), "c": chosen})
    for week, g in t.groupby("week", sort=True):
        now = set(g.district[g.c])
        if prev is not None and week.year == year:
            out[week] = len(now - prev)
        prev, year = now, week.year
    return pd.Series(out, dtype=float)


# ------------------------------------------------- one budget for the whole season
def _expected(p, score):
    """Expected number of flooded districts, by year and week of season."""
    return pd.Series(np.asarray(score)).groupby([p.week.dt.year.to_numpy(), p.week_of_season.to_numpy()]).sum()


def normal_season(p, score):
    """What an average past season looks like to the model, smoothed over three weeks."""
    return _expected(p, score).unstack(0).mean(axis=1).rolling(3, center=True, min_periods=1).mean()


def season_slots(p, score, normal, per_week):
    """Slots for each row's week, from a season budget of `per_week` times the number of weeks.

    Each Monday spends the share of the remaining budget that this week's expected floods
    make up of this week plus a normal rest of the season. Later weeks are never looked at.
    A season cut short by the end of the flood records has a smaller budget and a shorter rest.
    """
    plan = {}
    for year, e in _expected(p, score).groupby(level=0):
        e = e.droplevel(0).sort_index()
        left = per_week * len(e)
        for w, now in e.items():
            total = now + normal[(normal.index > w) & (normal.index <= e.index[-1])].sum()
            plan[year, w] = int(round(left * now / total)) if total > 0 else 0
            left -= plan[year, w]
    return np.array([plan[k] for k in zip(p.week.dt.year, p.week_of_season)])


__all__ = ["FEATURES", "GROUPS", "SIMPLE", "Logistic", "Boosted", "Platt", "tune", "steady_list", "weekly_changes",
           "normal_season", "season_slots"]
