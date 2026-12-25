"""The study is void if any of these fail."""
import numpy as np
import pandas as pd

from sailabdesk import config, features, ingest

W = pd.Timestamp("2022-07-11")


def _records(rows):
    return pd.DataFrame(rows, columns=["district", "start", "published"]).assign(
        start=lambda x: pd.to_datetime(x.start), published=lambda x: pd.to_datetime(x.published))


def _panel():
    return pd.DataFrame({"week": [W, W], "district": ["A", "B"]})


def test_history_ignores_floods_not_yet_reported():
    past = [("A", "2022-07-05", "2022-07-06")]
    future = [("B", "2022-07-12", "2022-07-13"),     # happens later
              ("B", "2022-07-08", "2022-07-11"),     # happened, but first reported on decision day
              ("B", "2021-08-01", "2023-01-01")]     # old flood, reported much later
    a = features.history(_records(past), _panel())
    b = features.history(_records(past + future), _panel())
    pd.testing.assert_frame_equal(a, b)
    assert a.set_index("district").flooded_last_week.to_dict() == {"A": 1, "B": 0}


def test_years_belong_to_one_split():
    s = config.load()["split"]
    years = [y for ys in s.values() for y in ys]
    assert len(years) == len(set(years))
    assert max(s["train"]) < min(s["tune"]) and max(s["calibrate"]) < min(s["test"])


def test_no_week_runs_past_the_end_of_the_flood_records():
    cfg = config.load()
    weeks = features.scorable(cfg, ingest.decision_dates(cfg))
    assert weeks.max() == pd.Timestamp("2026-07-20")          # its window ends on 27 July; the records on 1 August
    assert (weeks.year == 2026).sum() == 8 and (weeks.year == 2025).sum() == 18


def test_river_features_use_only_forecast_leads_inside_the_window(tmp_path):
    (tmp_path / "river").mkdir()
    lead = np.arange(11)
    np.savez(tmp_path / "river/axes.npz", issue=np.array([W], "datetime64[D]"), lead=lead)
    pts = pd.DataFrame({"row": [5], "district": ["A"], "2.0": [10.0], "20.0": [40.0]})
    a = np.full((1, 1, 11), 5.0, "float32")
    a[0, 0, 8:] = 999                                  # beyond 7 days
    np.save(tmp_path / "river/0.npy", a)
    f = features.river({"data_dir": tmp_path}, pts, [W], 7)
    assert f.river_peak_ratio2.item() == 0.5


def test_rain_norm_comes_from_training_years_only(tmp_path):
    cfg = config.load() | {"data_dir": tmp_path}
    (tmp_path / "rain").mkdir()
    rows, cols, lat, lon = ingest.rain_axes(cfg)
    import shapely
    d = pd.DataFrame({"district": ["A"], "geometry": [shapely.box(70, 30, 71, 31)]})
    weeks = pd.to_datetime(["2022-07-04", "2025-07-07"])
    def write(test_value):
        for w, v in zip(weeks, (9.0, test_value)):
            for n in (5, 10):
                np.save(tmp_path / f"rain/{n:02d}_{w:%Y%m%d}.npy", np.full((len(rows), len(cols)), v))
        return features.rain(cfg, d, weeks, [2022]).set_index("week")
    a, b = write(1.0), write(500.0)
    assert a.rain5_ratio.iloc[0] == b.rain5_ratio.iloc[0] == 0.9
