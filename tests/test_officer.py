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


def _call(name, **a):
    return {"choices": [{"message": {"tool_calls": [{"id": "x", "function": {"name": name, "arguments": json.dumps(a)}}]}}], "usage": {"completion_tokens": 7}}


def _script(*replies):
    left, seen = list(replies), []

    def ask(messages, **k):
        seen.append((messages, k))
        return left.pop(0) if len(left) > 1 else left[0]
    ask.seen = seen
    return ask


def test_a_supported_swap_goes_through(desk):
    out, new = desk.listed[4], desk.code[desk.order[5]]
    ask = _script(_call("upstream_of", district=new), _call("submit", swaps=[{"take_off": out, "put_on": new, "reason": f"{new} has a river at 50% of flood level"}], note=f"{new} is added."))
    r = officer.work(desk, ask)
    assert r["accepted"] and new in r["list"] and out not in r["list"] and len(r["list"]) == 5
    assert ask.seen[-1][0][-1]["role"] == "tool"


def test_invented_numbers_are_sent_back_and_then_dropped(desk):
    out, new = desk.listed[4], desk.code[desk.order[5]]
    ask = _script(_call("submit", swaps=[{"take_off": out, "put_on": new, "reason": "river at 212% of flood level"}], note=""))
    r = officer.work(desk, ask)
    assert not r["accepted"] and r["list"] == desk.listed and len(r["steps"]) == officer.MAX_TRIES
    assert "212" in ask.seen[-1][0][-1]["content"]


def test_a_number_must_belong_to_the_district_in_its_sentence(desk):
    desk.opening()
    a, b = desk.code[desk.order[1]], desk.code[desk.order[2]]
    assert officer.wrong_numbers(f"{a} has a river at 10% of flood level.", desk) == []
    assert officer.wrong_numbers(f"{b} has a river at 10% of flood level.", desk) == ["10"]


@pytest.mark.parametrize("bad", ["unseen", "listed", "not_listed"])
def test_illegal_swaps_are_refused(desk, bad):
    desk.opening()
    first, unseen = desk.listed[0], desk.code[desk.order[-1]]
    s = {"unseen": (first, unseen), "listed": (first, desk.listed[1]), "not_listed": (unseen, desk.code[desk.order[5]])}[bad]
    assert officer.problems(desk, [{"remove": s[0], "add": s[1], "reason": ""}], "")


def test_it_must_stop_looking_and_submit(desk):
    ask = _script(_call("find_outside", measure="river"))
    officer.work(desk, ask, looks=2)
    assert [t["function"]["name"] for t in ask.seen[2][1]["tools"]] == ["submit"]
    assert len(ask.seen) < 12


def test_no_names_or_dates_reach_the_model(desk):
    text = desk.opening() + json.dumps(desk.look_at([desk.listed[0]])) + officer.SYSTEM
    assert not any(w in text for w in ("Pakistan", "Sindh", "2024", "2022"))


def test_a_staff_note_is_shown_but_its_numbers_prove_nothing(desk):
    c = desk.code[desk.order[8]]
    desk.rows["note"] = ""
    desk.rows.loc[desk.at[c], "note"] = "River is at 900% here."
    assert desk.look_at([c])[0]["staff note"].startswith("River")
    assert officer.wrong_numbers(f"{c} has a river at 900%.", desk) == ["900"]


def test_an_unreadable_answer_costs_a_try_but_not_the_shift(desk, monkeypatch):
    import io
    import urllib.error

    def broken(*a, **k):
        raise urllib.error.HTTPError("x", 500, "cut off", {}, io.BytesIO(b""))
    monkeypatch.setattr(officer.urllib.request, "urlopen", broken)
    r = officer.work(desk)
    assert not r["accepted"] and r["list"] == desk.listed and [s["problem"] for s in r["steps"]] == ["unreadable"] * officer.MAX_TRIES


def test_a_cut_off_answer_does_not_spoil_the_next_try(desk):
    cut = _call("submit")
    cut["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"] = '{"swaps": [{"take_off": "D1"'
    ask = _script(cut, _call("submit", swaps=[], note="No change."))
    r = officer.work(desk, ask)
    assert r["accepted"] and [s.get("problem") for s in r["steps"]] == ["unreadable", None]
    assert not any("tool_calls" in m for m in ask.seen[-1][0])
