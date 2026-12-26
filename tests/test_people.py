import numpy as np
import pandas as pd

from sailabdesk import people

CFG = {"budget": {"primary": 1}, "seed": 3}


def panel():
    """Two weeks. The city (10 people) floods in week 1, the village (1 person) in both, the town (4) in week 2."""
    w = pd.to_datetime(["2021-06-07"] * 3 + ["2021-06-14"] * 3)
    return pd.DataFrame({"week": w, "district": ["city", "town", "village"] * 2, "population": [10.0, 4.0, 1.0] * 2,
                         "hist_rate": [1.0, 0.0, 3.0] * 2, "flooded": [1, 0, 1, 0, 1, 1]})


def test_people_and_districts_match_a_hand_count():
    p = panel()
    r = people.compare(p, pd.Series([0.4, 0.1, 0.9, 0.1, 0.5, 0.9]), CFG, [2021])
    # by chance: the village twice, 2 of 16 people. By people: city (4.0 against 0.4 and 0.9), then town (2.0 against 1.0 and 0.9)
    assert r["people"][people.CHANCE]["value"] == 2 / 16 and r["districts"][people.CHANCE] == 2
    assert r["people"][people.PEOPLE]["value"] == 14 / 16 and r["districts"][people.PEOPLE] == 2
    assert r["people"][people.BIGGEST]["value"] == 10 / 16 and r["people"][people.PAST]["value"] == 10 / 16     # the city both weeks
    assert r["people"][people.USUAL]["value"] == 2 / 16 and r["most_possible"] == 14 / 16
    assert r["different_districts"] == {people.USUAL: 1, people.CHANCE: 1, people.PEOPLE: 2, people.PAST: 1, people.BIGGEST: 1}
    assert [s["people"] for s in r["steps"]][0] == 2 / 16 and [s["people"] for s in r["steps"]][-1] == 14 / 16


def test_p2_needs_to_beat_both_simple_people_lists(monkeypatch):
    low = {people.PAST: 0.1, people.BIGGEST: -0.1}
    monkeypatch.setattr(people.ev, "bootstrap", lambda a, b=None, **k: {"value": 0.0, "low": next(it), "high": 1.0})
    it = iter([0.0] * 5 + [0.1, low[people.PAST], low[people.BIGGEST]] + [0.0] * 20)
    r = people.compare(panel(), pd.Series(np.linspace(0.1, 0.6, 6)), CFG, [2021])
    assert r["P1"]["supported"] and not r["P2"]["supported"]
