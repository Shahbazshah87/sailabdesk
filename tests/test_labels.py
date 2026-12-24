import numpy as np
import pandas as pd
import shapely

from sailabdesk import labels


def _districts():
    return pd.DataFrame({"district": ["A", "B"], "geometry": [shapely.box(0, 0, 1, 1), shapely.box(1, 0, 2, 1)]})


def test_assignment_rule():
    geo = np.array([shapely.box(.1, .1, .2, .2),     # inside A
                    shapely.box(.9, 0, 1.9, 1),      # mostly B
                    shapely.box(-5, -5, 5, 5),       # province-sized: dropped
                    shapely.box(7, 7, 8, 8),         # elsewhere
                    shapely.Point(1.5, .5)])         # a bare point in B
    assert labels.assign(geo, _districts()).tolist() == [0, 1, -1, -1, 1]


def test_window_excludes_decision_day_and_has_no_gaps():
    weeks = pd.to_datetime(["2022-07-04", "2022-07-11"])
    rec = pd.DataFrame({"district": "A", "start": pd.to_datetime(
        ["2022-07-04", "2022-07-05", "2022-07-11", "2022-07-12", "2022-07-18", "2022-07-19"])})
    n = labels.weekly_labels(rec, ["A", "B"], weeks, 7).set_index(["week", "district"]).records
    assert n[(weeks[0], "A")] == 2      # 5 and 11 July; 4 July is the decision day
    assert n[(weeks[1], "A")] == 2      # 12 and 18 July; 19 July is beyond the horizon
    assert n.xs("B", level="district").sum() == 0
