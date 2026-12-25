import numpy as np
import pandas as pd

from sailabdesk.flow import upstream_weights


def _links(rows):
    return pd.DataFrame(rows, columns=["link", "down", "area_m2"])


def test_water_is_followed_across_a_gap_and_fades():
    # 1 (A) -> 2 (abroad) -> 3 (B) -> 4 (B) -> 5 (C); 6 is a tiny stream from D
    links = _links([(1, 2, 1e9), (2, 3, 2e9), (3, 4, 3e9), (4, 5, 4e9), (5, -1, 5e9), (6, 3, 1e6)])
    w = upstream_weights(links, {1: "A", 3: "B", 4: "B", 5: "C", 6: "D"}, list("ABCD"))
    a, b, c, d = range(4)
    assert np.isclose(w[b, a], 1 / 4) and np.isclose(w[c, b], 4 / 5)
    assert np.isclose(w[c, a], 0.7 * 1 / 5)
    assert w[a].sum() == 0 and w[:, c].sum() == 0 and w[:, d].sum() == 0


def test_a_river_along_a_border_does_not_flow_back():
    # A -> B -> A -> B -> C: only the last exit from A counts, and B never feeds A
    links = _links([(1, 2, 1e9), (2, 3, 1e9), (3, 4, 1e9), (4, 5, 1e9), (5, -1, 1e9)])
    w = upstream_weights(links, {1: "A", 2: "B", 3: "A", 4: "B", 5: "C"}, list("ABC"))
    assert w[1, 0] == 1 and w[0, 1] <= 1 and w[2, 1] == 1
    assert w[0].sum() == 0
