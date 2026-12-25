import numpy as np
import pandas as pd

from sailabdesk import flow


def _links(rows):
    return pd.DataFrame(rows, columns=["link", "down", "area_m2"])


def test_water_is_followed_across_a_gap_between_districts():
    # 1 (A) -> 2 (abroad) -> 3 (B) -> 4 (B) -> 5 (C)
    links = _links([(1, 2, 1e9), (2, 3, 2e9), (3, 4, 3e9), (4, 5, 4e9), (5, -1, 5e9), (6, 3, 1e6)])
    c = flow.crossings(links, {1: "A", 3: "B", 4: "B", 5: "C", 6: "A"})
    assert c == {("A", "B"): 1e9, ("B", "C"): 4e9}          # the tiny stream 6 is ignored


def test_weights_point_downstream_and_fade():
    w = flow.upstream_weights({("A", "B"): 3e9, ("B", "A"): 1e9, ("D", "B"): 2e9, ("B", "C"): 4e9}, list("ABCD"))
    a, b, c, d = range(4)
    assert w[b, a] == 0.5 and w[b, d] == 0.5                # net 2 from A, 2 from D
    assert w[a].sum() == 0 and w[c, b] == 1
    assert np.isclose(w[c, a], 0.7 * 0.5)                   # two districts away
