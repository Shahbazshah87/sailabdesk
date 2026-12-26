import json
import pickle

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from sailabdesk.web.app import create_app

W = "2024-07-01"


class FakeModel:
    def __call__(self, p, year):
        return (p.rain5_mean / 100).to_numpy()

    raw = __call__


@pytest.fixture
def client(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "site.json").write_text(json.dumps({"weeks": [{"week": W}], "districts": [{"id": "A", "name": "Alpha"}, {"id": "B", "name": "Beta"}]}))
    (site / f"week-{W}.json").write_text("[]")
    panel = pd.DataFrame({"week": pd.Timestamp(W), "district": ["A", "B"], "rain5_mean": [10.0, 30.0],
                          "river_log_flow": np.log1p([5.0, 5.0])})
    with (site / "whatif.pkl").open("wb") as fh:
        pickle.dump({"panel": panel, "predict": FakeModel()}, fh)
    return TestClient(create_app(site, tmp_path / "d.sqlite"))


def test_pages_and_data(client):
    assert "SailabDesk" in client.get("/").text
    assert client.get(f"/data/week-{W}.json").json() == []
    assert client.get("/data/whatif.pkl").status_code == 404
    assert client.get("/data/..%2Fd.sqlite").status_code == 404


def test_accept_then_override_reach_log_and_csv(client):
    ok = {"week": W, "slots": 5, "district": "A"}
    assert client.post("/api/decisions", json=ok | {"action": "accept"}).status_code == 201
    r = client.post("/api/decisions", json=ok | {"action": "override", "replacement": "B", "reason": "=1+1 road cut"})
    assert r.status_code == 201
    log = client.get("/api/decisions").json()
    assert [d["action"] for d in log] == ["override", "accept"] and log[0]["replacement"] == "B"
    csv = client.get("/api/decisions.csv").text
    assert "A,Alpha,override,B,Beta,'=1+1 road cut" in csv and csv.count("\n") == 3


@pytest.mark.parametrize("bad", [
    {"action": "override", "replacement": "B", "reason": "  "},
    {"action": "override", "reason": "why"},
    {"action": "delete"}])
def test_bad_decisions_are_refused(client, bad):
    assert client.post("/api/decisions", json={"week": W, "slots": 5, "district": "A"} | bad).status_code == 422


def test_unknown_week_or_district(client):
    assert client.post("/api/decisions", json={"week": "2020-01-01", "slots": 5, "district": "A", "action": "accept"}).status_code == 404
    assert client.post("/api/whatif", json={"week": W, "district": "Z"}).status_code == 404


def test_whatif_changes_only_the_chosen_district(client):
    r = client.post("/api/whatif", json={"week": W, "district": "A", "rain": 5}).json()
    assert r["before"] == {"p": 0.1, "rank": 2} and r["after"] == {"p": 0.5, "rank": 1}
    again = client.post("/api/whatif", json={"week": W, "district": "A"}).json()
    assert again["after"]["p"] == 0.1                       # the stored data was not modified


def test_new_model_sits_beside_the_old_one_only_where_it_was_scored(tmp_path):
    from sailabdesk import publish
    from sailabdesk.web.app import WhatIf
    site, w = tmp_path / "site", pd.Timestamp("2024-07-01")
    site.mkdir(); (tmp_path / "second").mkdir()
    weeks = [{"week": x, "planned": 1} for x in ("2024-07-01", "2025-07-07")]
    (site / "site.json").write_text(json.dumps({"weeks": weeks, "districts": [{"id": "A", "name": "Alpha"}, {"id": "B", "name": "Beta"}]}))
    row = lambda i, p, n: {"id": i, "p": p, "usual": i == "A", "reports": n, "why": []}
    for x in weeks:
        (site / f"week-{x['week']}.json").write_text(json.dumps([row("A", 0.3, 0), row("B", 0.2, 2)]))
    panel = pd.DataFrame({"week": w, "district": ["B", "A"], "rain5_mean": [30.0, 10.0], "river_log_flow": np.log1p([5.0, 5.0]), "planned": 2, "population": [1.0, 100.0]})
    old = {"panel": pd.DataFrame({"week": w, "district": ["A", "B"], "rain5_mean": [3.0, 2.0], "river_log_flow": 0.0, "population": [100.0, 1.0]}), "predict": FakeModel()}
    (site / "whatif.pkl").write_bytes(pickle.dumps(old))
    cfg = {"data_dir": tmp_path, "seed": 1, "budget": {"primary": 1}}
    assert not publish.add_new_model(cfg)                    # nothing stored yet, so the website stays as it was
    why = pd.DataFrame({"up_rain": [0.9, -0.1], "hist_rate": [0.1, 0.5]})
    (tmp_path / "second/desk.pkl").write_bytes(pickle.dumps({"panel": panel, "predict": FakeModel(), "why": why, "upstream": {"B": ["A"], "A": []}}))
    assert publish.add_new_model(cfg) and publish.add_new_model(cfg)           # a second time changes nothing
    c = TestClient(create_app(site, tmp_path / "d.sqlite"))
    a, b = c.get("/data/week-2024-07-01.json").json()
    assert (a["p"], a["new"]["p"], b["new"]["p"]) == (0.3, 0.1, 0.3) and b["new"]["why"][0] == ["Rain forecast in districts upstream", 0.9]
    assert all("new" not in r for r in c.get("/data/week-2025-07-07.json").json())
    s = c.get("/data/site.json").json()
    assert s["new"]["hits"] == {"new": 1, "old": 0, "usual": 0} and s["new"]["slots"] == 1 and s["new"]["years"] == [2024]
    assert s["weeks"][0]["planned_new"] == 2 and "planned_new" not in s["weeks"][1]
    ask = lambda model, week="2024-07-01": c.post("/api/whatif", json={"week": week, "district": "B", "model": model})
    assert ask("new").json()["before"] == {"p": 0.3, "rank": 1} and ask("old").json()["before"] == {"p": 0.02, "rank": 2}
    # by people: A has 100 people and a score of 0.1, B has 1 and 0.3. Only B flooded, so the list by people reaches nobody.
    assert s["new"]["reached"]["new"][0] == {"districts": 1, "people": 1.0} and s["new"]["reached"]["new"][-1] == {"districts": 0, "people": 0.0}
    assert s["new"]["people"] == {"A": 100, "B": 1} and b["new"]["raw"] == 0.3
    r = c.post("/api/whatif", json={"week": "2024-07-01", "district": "B", "model": "new", "people": 1}).json()
    assert r["before"] == {"p": 0.3, "rank": 2}                # the chance stays, the rank follows the slider
    assert ask("new", "2025-07-07").status_code == 404 and WhatIf(week=w.date(), district="B").model == "old"


def test_every_district_and_interface_string_has_urdu():
    import re
    from sailabdesk.publish import PLAIN
    from sailabdesk.web.app import STATIC
    ur = (STATIC / "ur.js").read_text(encoding="utf-8")
    text, places = ur.split("const UR_PLACES")
    keys = lambda s: set(re.findall(r'"([^"]+)":\s*"', s))
    app, page = ((STATIC / f).read_text(encoding="utf-8") for f in ("app.js", "index.html"))
    either = {k for pair in re.findall(r'\bT\([^";]*\? "([^"]+)" : "([^"]+)"', app) for k in pair}      # T(x ? "one" : "other")
    assert {"Hide what happened", "No flood reported"} <= either
    used = either | set(re.findall(r'\bT\("([^"]+)"', app)) | set(re.findall(r'data-(?:t|label)="([^"]+)"', page)) | set(PLAIN.values())
    assert not used - keys(text)
    assert len(re.findall(r"\bT = ", app)) == 1, "a local T would hide the translation function"
    names = (STATIC.parents[2] / "../data/districts.parquet").resolve()
    if names.exists():
        import pandas as pd
        d = pd.read_parquet(names, columns=["name", "province"])
        assert not (set(d["name"]) | set(d.province)) - keys(places)


def test_officer_page_shows_names_not_codes_and_takes_decisions(client, tmp_path):
    from sailabdesk import publish
    (tmp_path / "officer").mkdir()
    pd.DataFrame({"week": pd.Timestamp("2022-07-04"), "district": ["A", "B"], "chance": [40.0, 30.0], "river": [50.0, np.nan], "rain5": [5.0, 90.0],
                  "rain_ratio": [1.0, 3.0], "last_week": 0, "flooded": [0, 1]}).to_parquet(tmp_path / "officer/facts.parquet")
    steps = [{"tool": "find_outside", "input": {"measure": "river"}}, {"tool": "upstream_of", "input": {"district": "D7"}}, {"tool": "upstream_of", "input": {"district": "D99"}, "problem": "unknown district D99"},
             {"tool": "submit", "input": {}, "problem": ["These numbers in the reason for D7 do not match the facts: 12."]}, {"tool": None, "problem": "unreadable"}, {"tool": "submit", "input": {}}]
    shift = {"week": "2022-07-04", "given": ["A"], "eight": ["A", "B"], "codes": {"D3": "A", "D7": "B"}, "accepted": True, "steps": steps,
             "swaps": [{"remove": "D3", "add": "D7", "reason": "D7 has 3 times normal rain."}]}
    (tmp_path / "officer/shift_2022-07-04.json").write_text(json.dumps(shift))
    (tmp_path / "officer/shift_2019-07-01.json").write_text(json.dumps(shift | {"week": "2019-07-01"}))
    assert publish.officer({"data_dir": tmp_path}, [2021, 2022]) == 1                  # practice weeks stay out
    c = TestClient(create_app(tmp_path / "site", tmp_path / "d2.sqlite"))
    w = c.get("/data/officer.json").json()["weeks"][0]
    assert w["swaps"] == [{"remove": "A", "add": "B", "reason": "{B} has 3 times normal rain."}]
    assert w["steps"] == [{"tool": "find_outside", "measure": "river"}, {"tool": "upstream_of", "district": "B"}, {"tool": "upstream_of", "district": None, "problem": "tool"}, {"tool": "submit", "problem": "numbers"}, {"tool": None, "problem": "unreadable"}, {"tool": "submit"}]
    assert w["facts"]["B"] == {"p": 0.3, "river": None, "rain5": 90, "rain5x": 3.0, "last": False, "flooded": True} and w["floods"] == 1
    d = {"week": "2022-07-04", "slots": 5, "district": "A", "action": "override", "replacement": "B", "reason": "Duty officer: Beta has 3 times normal rain."}
    assert c.post("/api/decisions", json=d).status_code == 201
