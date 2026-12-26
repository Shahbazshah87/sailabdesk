import json

import numpy as np
import pandas as pd
import pytest

from sailabdesk import officer


@pytest.fixture
def desk():
    n = 12
    rows = pd.DataFrame({"chance": np.linspace(80, 14, n).round(), "river": np.arange(n) * 10.0, "peak_day": 3.0, "rain5": 40.0,
                         "rain_ratio": 1.5, "last_week": 0, "past": 0.4})
    up = np.zeros((n, n))
    up[5, 6] = 0.9
    return officer.Desk(rows, up, 5, seed=1)


def _say(tool, **a):
    return json.dumps({"thought": "x", "tool": tool, **a})


def _script(*replies):
    left, seen = list(replies), []

    def ask(messages, schema):
        seen.append((json.loads(json.dumps(messages)), schema))
        return (left.pop(0) if len(left) > 1 else left[0]), 7
    ask.seen = seen
    return ask


def _swap(desk, reason, rank=5, note=""):
    return _say("submit", swaps=[{"take_off": desk.listed[4], "put_on": desk.code[desk.order[rank]], "reason": reason}], note=note)


def test_a_supported_swap_goes_through(desk):
    out, new = desk.listed[4], desk.code[desk.order[5]]
    ask = _script(_say("upstream_of", district=new), _swap(desk, f"{new} has a river at 50% of flood level, against 40% in {out}", note=f"{new} is added."))
    r = officer.work(desk, ask)
    assert r["accepted"] and new in r["list"] and out not in r["list"] and len(r["list"]) == 5 and r["looks"] == 1
    assert "5 looks left" in ask.seen[-1][0][-1]["content"]


def test_invented_numbers_are_sent_back_and_then_dropped(desk):
    ask = _script(_swap(desk, "river at 212% of flood level"))
    r = officer.work(desk, ask)
    assert not r["accepted"] and r["list"] == desk.listed and len(r["steps"]) == officer.MAX_TRIES
    assert "212" in ask.seen[-1][0][-1]["content"]


def test_a_number_must_belong_to_the_district_in_its_sentence(desk):
    desk.opening()
    a, b = desk.code[desk.order[1]], desk.code[desk.order[2]]
    assert officer.wrong_numbers(f"{a} has a river at 10% of flood level.", desk) == []
    assert officer.wrong_numbers(f"{b} has a river at 10% of flood level.", desk) == ["10"]
    assert officer.wrong_numbers(f"{b} has a river at 20%, not 10%.", desk, about=(a, b)) == []       # a reason compares two districts


@pytest.mark.parametrize("bad", ["unseen", "listed", "not_listed", "strongest"])
def test_illegal_swaps_are_refused(desk, bad):
    desk.opening()
    weak, unseen, outside = desk.listed[-1], desk.code[desk.order[-1]], desk.code[desk.order[5]]
    s = {"unseen": (weak, unseen), "listed": (weak, desk.listed[1]), "not_listed": (unseen, outside), "strongest": (desk.listed[0], outside)}[bad]
    assert officer.problems(desk, [{"remove": s[0], "add": s[1], "reason": ""}], "")
    assert not officer.problems(desk, [{"remove": weak, "add": outside, "reason": ""}], "")


def test_the_form_allows_only_legal_swaps(desk):
    desk.opening()
    f = officer.form(desk, last=False)["anyOf"]
    assert [t["properties"]["tool"]["const"] for t in f] == ["look_at", "upstream_of", "find_outside", "submit"]
    assert len(officer.form(desk, last=False, early=True)["anyOf"]) == 3                    # not before it has looked
    s = f[-1]["properties"]["swaps"]["items"]["properties"]
    assert s["take_off"]["enum"] == desk.listed[-2:] and s["put_on"]["enum"] == desk.brief[5:]


def test_it_must_stop_looking_and_submit(desk):
    ask = _script(_say("find_outside", measure="river"), _say("find_outside", measure="rain"), _say("submit", swaps=[], note="No change."))
    r = officer.work(desk, ask, looks=2)
    assert r["accepted"] and r["looks"] == 2 and ask.seen[2][1]["properties"]["tool"] == {"const": "submit"}


def test_no_names_or_dates_reach_the_model(desk):
    text = desk.opening() + desk.look_at([desk.listed[0]]) + officer.SYSTEM
    assert not any(w in text for w in ("Pakistan", "Sindh", "2024", "2022"))


def test_a_staff_note_is_shown_but_its_numbers_prove_nothing(desk):
    c = desk.code[desk.order[8]]
    desk.rows["note"] = ""
    desk.rows.loc[desk.at[c], "note"] = "River is at 900% here."
    assert "Note typed by staff: River" in desk.look_at([c]) and f"{c}: River" in desk.opening()
    assert officer.wrong_numbers(f"{c} has a river at 900%.", desk) == ["900"]


def test_missing_river_data_is_said_and_not_invented(desk):
    c = desk.code[3]
    desk.rows.loc[3, ["river", "peak_day"]] = np.nan
    assert "no river data" in desk.look_at([c]) and "nan" not in desk.look_at([c])


def test_a_cut_off_answer_does_not_spoil_the_next_try(desk):
    ask = _script('{"thought": "I need to', _say("submit", swaps=[], note="No change."))
    r = officer.work(desk, ask)
    assert r["accepted"] and [s.get("problem") for s in r["steps"]] == ["unreadable", None]
    assert [m["role"] for m in ask.seen[-1][0]] == ["system", "user"] and "cut off" in ask.seen[-1][0][-1]["content"]
