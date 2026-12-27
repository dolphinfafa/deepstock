from datetime import date, timedelta
from itertools import permutations

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_release_stream as s


VALUES = {s.amount(v): v for v in (-300, -100, -50, 0, 25, 50, 100, 150, 300, 400)}


def entry(p, d, v, kind="1"):
    return kind, p, d, s.amount(v) if type(v) is int else v


BASE = [
    entry("20160930", "20161020", 50),
    entry("20161231", "20170420", 100),
    entry("20170930", "20171026", 25),
]


def at(items, cut="20171031", source="joined"):
    return next(s.snapshots(items, [cut]))[1][source]


def test_same_day_correction_and_next_release_never_change_a_prefix():
    change = entry("20161231", "20171031", -100)
    new = entry("20171231", "20180321", 400)
    expected = at(BASE)
    assert s.total(expected, VALUES) == 75
    for items in permutations([*BASE, change, new]):
        assert at(items) == expected
    cuts = ["20171031", "20171130", "20180321", "20180322"]
    history = dict(s.snapshots(BASE + [change, new], cuts))
    assert [s.total(history[d]["1"], VALUES) for d in cuts] == [75, -125, -125, 400]
    assert history[cuts[0]]["joined"] == expected
    history[cuts[0]]["1"][0][4].clear()
    assert history[cuts[1]]["1"][0][4] == ["1"]


def test_newer_incomplete_period_and_ties_are_never_filled_from_older_earnings():
    items = [BASE[1], BASE[2]]
    sparse = at(items)
    assert s.total(sparse, VALUES) is None and sparse[0][1] == "20170930"
    assert sparse[2][2:4] == [None, None]
    assert s.total(at([BASE[1]]), VALUES) == 100
    new = entry("20160930", "20161020", 50, "5")
    assert s.total(at(items + [new]), VALUES) == 75 and at(items + [new], source="1") == sparse
    assert at(BASE + [new])[-1][4] == ["1", "5"]
    dispute = entry("20160930", "20161020", -50, "5")
    assert at(BASE + [dispute])[-1][3] == "?"
    assert s.total(at(BASE + [dispute]), VALUES) is None
    assert s.total(at(BASE + [BASE[0]]), VALUES) == 75
    missing = entry("20160930", "20171027", "-")
    assert s.total(at(BASE + [missing]), VALUES) is None


def test_later_comparison_only_supplies_a_dated_warning():
    comp = entry("20160930", "20171030", -300, "4")
    assert s.warning(at(BASE + [comp], "20171030")) is None
    assert s.warning(at(BASE + [comp])) == "different"
    assert s.total(at(BASE + [comp]), VALUES) == 75
    for value in ("!", "-", 0):
        other = entry("20160930", "20171030", value, "4")
        assert s.warning(at(BASE + [comp, other])) == "ambiguous"
    restated = entry("20160930", "20171031", 0)
    assert s.warning(at(BASE + [comp, restated], "20171101")) is None
    assert s.total(at(BASE + [comp, restated], "20171101"), VALUES) == 125


def test_terminal_version_is_a_separate_negative_control():
    def compare(base, future):
        rows = at(base)
        final = s.terminal(base + future)["joined"]
        return s.later_effect(rows, s.total(rows, VALUES), final, VALUES, "20171031")

    assert compare(BASE, [entry("20161231", "20171031", -100)])["opposite"] == 1
    assert compare(BASE, [entry("20161231", "20171031", 100)])["same_amount"] == 1
    assert compare(BASE[1:], [entry("20160930", "20171031", 50)])["would_fill"] == 1
    assert compare(BASE, [entry("20161231", "20171031", 150), entry("20160930", "20171101", 100)])["offsetting"] == 1
    assert compare(BASE, [entry("20171231", "20180105", 400)])["unchanged"] == 1
    assert compare(BASE, [entry("20161231", "20171031", "-")])["would_lose"] == 1


def test_wrong_source_time_key_or_fingerprint_blocks():
    for row in (entry("20160331", "20160331", 25), entry("20160131", "20170225", 0),
                entry("20160331", "20170230", 0), entry("20161231", "20210101", 0),
                entry("20160930", "20161021", "!", "5"), entry("20160930", "20161021", 0, "9")):
        with pytest.raises(DataQualityError):
            at([row])
    for cuts in ([], ["20171031"] * 2, ["20171229", "20171031"], ["20210101"], ["2010-01-01"]):
        with pytest.raises(DataQualityError):
            list(s.snapshots(BASE, cuts))
    for wrong in ({}, {**VALUES, s.amount(25): 0}):
        with pytest.raises(DataQualityError):
            s.total(at(BASE), wrong)
    with pytest.raises(DataQualityError):
        s.total(at(BASE)[:-1], VALUES)
    with pytest.raises(DataQualityError):
        s.verify_reference({"1": at(BASE)}, [("1", "current", "20170930", "20171030", s.amount(25), None, None)])


def test_each_consecutive_day_matches_a_physical_prefix_before_the_date():
    schedule = [entry("20160930", (date(2017, 10, 27) + timedelta(days=k)).strftime("%Y%m%d"), v)
                for k, v in enumerate([25, 50, -300, 0, 150])]
    days = [(date(2017, 10, 26) + timedelta(days=k)).strftime("%Y%m%d") for k in range(9)]
    rows = BASE + schedule
    for cutoff, state in s.snapshots(rows[::-1], days):
        prefix = [r for r in rows if r[2] < cutoff]
        for key in s.SOURCES:
            assert state[key] == at(prefix, cutoff, key)
