import numpy as np
import pandas as pd
import pytest

from sailabdesk import evaluate as ev

WEEK = np.repeat([1, 2], 4)
FLOOD = np.array([1, 1, 0, 0, 0, 1, 0, 0])
SCORE = np.array([.9, .1, .8, .2, .7, .6, .1, .0])


def test_coverage_by_hand():
    # week 1 picks items 0,2 (one flood of two); week 2 picks 4,5 (one of one) -> 2/3
    h = ev.weekly_hits(FLOOD, ev.top_k(SCORE, WEEK, 2), WEEK)
    assert h["hit"].tolist() == [1, 1] and h["all"].tolist() == [2, 1]
    assert ev.coverage(h) == pytest.approx(2 / 3)


def test_exactly_k_slots_even_with_ties():
    chosen = ev.top_k(np.zeros(40), np.repeat([1, 2], 20), 5, seed=3)
    assert pd.Series(chosen).groupby(np.repeat([1, 2], 20)).sum().tolist() == [5, 5]


def test_slots_can_change_by_week():
    chosen = ev.top_k(SCORE, WEEK, np.repeat([1, 3], 4))
    assert chosen.tolist() == [True, False, False, False, True, True, True, False]


def test_paired_bootstrap_of_identical_methods_is_zero():
    h = ev.weekly_hits(FLOOD, ev.top_k(SCORE, WEEK, 1), WEEK)
    assert ev.bootstrap(h, h, n=200) == {"value": 0, "low": 0, "high": 0}


def test_missing_scores_are_refused():
    with pytest.raises(ValueError):
        ev.top_k([np.nan, 1], [1, 1], 1)
