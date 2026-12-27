"""Controls for dated attribution of the outstanding same-period income positions."""
from collections import defaultdict

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_other_additions import PUBLIC, active, compare, component, readings

A, B = "a" * 64, "b" * 64
D, L = "20190415", "20190630"
CODE, P = "000030.SZ", "20181231"


def copy(d=D, token=A, state="cancelled", filename="1.PDF"):
    stamp = d[:4] + "-" + d[4:6] + "-" + d[6:]
    return dict(symbol=CODE, period=P, publication=d, state=state, basis="paired_tables",
                amount_sha256=token, source=PUBLIC + "finalpage/" + stamp + "/" + filename,
                document_sha256=B)


def test_later_visible_match_does_not_backdate():
    primary = {(CODE, P): copy()}
    extra = {(CODE, P): [copy(L, B, "revised")]}
    first = compare(readings(CODE, P, L, primary, extra), D, B)
    assert first["last"] == "different" and first["after"] == 0
    later = compare(readings(CODE, P, "20190701", primary, extra), D, B)
    assert later["last"] == "same" and later["exact"] == "different" and later["any_change"]
    assert later["any_marked"] and not later["last_marked"] and later["after"] == 1


def test_same_day_versions_do_not_break_ties():
    p = {(CODE, P): copy()}
    extras = {(CODE, P): [copy(filename="2.PDF")]}
    review = compare(readings(CODE, P, L, p, extras), D, A)
    assert review["first"] == review["last"] == review["exact"] == "tie"
    with pytest.raises(DataQualityError, match="unordered"):
        readings(CODE, P, L, p, {(CODE, P): [copy()]})


def test_unread_and_absent_are_separate():
    seq = readings(CODE, P, L, {(CODE, P): copy(token="")}, {})
    assert compare(seq, D, A)["exact"] == "unread"
    assert compare(seq, "20190416", A)["exact"] == "absent"
    with pytest.raises(DataQualityError, match="precision"):
        compare([dict(date=D, amount="1", state="previous")], D, B)


def test_component_requires_original_stamp_and_ignores_equal_cutoff():
    index = defaultdict(list)
    index[CODE, P, "joined"] = [[D, A, ["5"]], [L, B, ["1"]]]
    index[CODE, P, "4"] = [["20190610", B, ["4"]], [L, A, ["4"]]]
    before = ["annual", P, None, None, []]
    anchor = ["annual", P, D, A, "feed", D]
    now = ["annual", P, D, A, ["5"], "20190610", B]
    args = (index, {(CODE, P): copy()}, {})
    r = component(CODE, L, before, now, anchor, *args)
    assert r["missing"] and r["alerts"] == ["later_comparative", "title_warning"]
    assert r["histories"]["joined"] == [[D, A, ["5"]]]
    with pytest.raises(DataQualityError, match="stamp"):
        component(CODE, L, before, now, [*anchor[:2], L, *anchor[3:]], *args)
    with pytest.raises(DataQualityError, match="history"):
        active(index[CODE, P, "joined"], [D, A, ["5"]])
