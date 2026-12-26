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

    def ask(messages, schema, retry=0):
        seen.append((json.loads(json.dumps(messages)), schema))
        return (left.pop(0) if len(left) > 1 else left[0]), 7
    ask.seen = seen
    return ask


def _swap(desk, reason, rank=9):
    return _say("submit", swaps=[{"take_off": desk.listed[4], "put_on": desk.code[desk.order[rank]], "reason": reason}])


def test_a_supported_swap_goes_through(desk):
    out, new = desk.listed[4], desk.code[desk.order[9]]
    ask = _script(_say("find_outside", measure="river"), _swap(desk, f"{new} has a river at 90% of flood level, against 40% in {out}"))
    r = officer.work(desk, ask)
    assert r["accepted"] and new in r["list"] and out not in r["list"] and len(r["list"]) == 5 and r["looks"] == 1
    assert "3 looks left" in ask.seen[-1][0][-1]["content"]


def test_invented_numbers_are_sent_back_and_then_dropped(desk):
    desk.find_outside("river")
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


@pytest.mark.parametrize("bad", ["unseen", "listed", "not_listed", "strongest", "calm", "twice"])
def test_illegal_swaps_are_refused(desk, bad):
    desk.opening()
    weak, wet, calm = desk.listed[-1], desk.code[desk.order[9]], desk.code[desk.order[5]]
    if bad == "unseen":
        assert officer.problems(desk, [{"remove": weak, "add": wet, "reason": ""}])
    desk.find_outside("river")
    assert not officer.problems(desk, [{"remove": weak, "add": wet, "reason": ""}])
    s = {"unseen": (weak, "D99"), "listed": (weak, desk.listed[1]), "not_listed": (wet, calm), "strongest": (desk.listed[0], wet), "calm": (weak, calm), "twice": (desk.listed[-2], wet)}[bad]
    first = [{"remove": weak, "add": wet, "reason": ""}] if bad == "twice" else []
    assert officer.problems(desk, first + [{"remove": s[0], "add": s[1], "reason": ""}])


def test_high_rivers_upstream_count_as_danger(desk):
    desk.opening()
    c, up = desk.code[5], desk.code[6]
    assert not desk.danger(c)
    desk.rows.loc[6, "river"] = 130.0
    assert f"{up} " in desk.upstream_of(c) and "HIGH river 130%" in desk.facts(up) and desk.danger(c)


def test_the_form_allows_only_legal_and_new_steps(desk):
    desk.opening()
    names = lambda f: [t["properties"]["tool"]["const"] for t in f["anyOf"]]
    f = officer.form(desk, last=False)
    assert names(f) == ["find_outside", "upstream_of", "submit"] and names(officer.form(desk, last=False, early=True)) == ["find_outside", "upstream_of"]
    s = f["anyOf"][-1]["properties"]["swaps"]["items"]["properties"]
    assert s["take_off"]["enum"] == desk.listed[-2:] and s["put_on"]["enum"] == desk.brief[5:]
    desk.asked.add(("find_outside", "river"))
    assert officer.form(desk, last=False)["anyOf"][0]["properties"]["measure"]["enum"] == ["rain", "chance"]


def test_it_must_stop_looking_and_submit(desk):
    ask = _script(_say("find_outside", measure="river"), _say("find_outside", measure="rain"), _say("submit", swaps=[]))
    r = officer.work(desk, ask, looks=2)
    assert r["accepted"] and r["looks"] == 2 and ask.seen[2][1]["properties"]["tool"] == {"const": "submit"}


def test_no_names_or_dates_reach_the_model(desk):
    text = desk.opening() + desk.facts(desk.listed[0]) + officer.SYSTEM
    assert not any(w in text for w in ("Pakistan", "Sindh", "2024", "2022"))


def test_a_staff_note_is_shown_but_its_numbers_prove_nothing(desk):
    c = desk.code[desk.order[8]]
    desk.rows["note"] = ""
    desk.rows.loc[desk.at[c], "note"] = "River is at 900% here."
    assert "Note typed by staff: River" in desk.facts(c) and "Note typed by staff: River" in desk.opening()
    assert officer.wrong_numbers(f"{c} has a river at 900%.", desk) == ["900"]


def test_missing_river_data_is_said_and_not_invented(desk):
    c = desk.code[3]
    desk.rows.loc[3, ["river", "peak_day"]] = np.nan
    assert "no river data" in desk.facts(c) and "nan" not in desk.facts(c) and not desk.danger(c)


def test_a_cut_off_answer_does_not_spoil_the_next_try(desk):
    ask = _script('{"thought": "I need to', _say("submit", swaps=[]))
    r = officer.work(desk, ask)
    assert r["accepted"] and [s.get("problem") for s in r["steps"]] == ["unreadable", None]
    assert [m["role"] for m in ask.seen[-1][0]] == ["system", "user"] and "cut off" in ask.seen[-1][0][-1]["content"]
