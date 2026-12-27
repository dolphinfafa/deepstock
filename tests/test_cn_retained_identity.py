"""Historical code, dates, title ambiguity, and incomplete interval controls for supplemental covers."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_comparative_retained import audited_links, evaluate, ordinal, start
from scripts.report_cn_retained_identity import sensitivity, support


NAME = "a" * 64
CODE = "600000"
ORG = "cninfo1"


def posting(day="2018-03-12", label="2017\u5e74\u5e74\u5ea6\u62a5\u544a\u6458\u8981", number=1, org=ORG):
    stamp = datetime.fromisoformat(day).replace(tzinfo=timezone(timedelta(hours=8)))
    return [CODE, "finalpage/" + day + "/" + str(number) + ".PDF", label, int(stamp.timestamp() * 1000), 24, org]


def source():
    entry = posting()
    path = entry[1]
    row = dict(publisher="name_only", code=CODE, period="20180331", legal=NAME, stamp="20180415", anchors=[],
               label="unmarked", complete=True, warnings=[], signed_blocked=False, scope_blocked=False,
               combined=dict(current="1", compared="2", before=None, conflicting=False), quarter="interim")
    both = dict(status="direct", complete=True, printed=True, name=NAME, valid=True, code=CODE, form="summary",
                period="20171231")
    data = dict(code=CODE, path=path, period="20171231", day="20180312", organization=ORG, kb=24, role="summary")
    interval = set(range(ordinal(start(row["stamp"])), ordinal(row["stamp"])))
    return row, {CODE: ORG}, {CODE: interval}, {CODE: {path: entry}}, {path: data}, {path: both}, {NAME: {(CODE, ORG)}}


def test_positive_requires_complete_search_and_never_overwrites_amounts_or_existing_subjects():
    data = source()
    frozen = deepcopy(data)
    review = evaluate(*data)
    assert review["result"] == "supported" and review["supports"] == list(data[5])
    assert review["days"] == 550 and review["absent"] == 0
    assert support({"subject": data[0]}, {"subject": review})["paired"] == 1 and data == frozen
    assert sensitivity({"subject": data[0]}, {"subject": review})["all_held"] == 1
    less = deepcopy(review)
    less["evidence"]["missing"].append("missing")
    assert not sensitivity({"subject": data[0]}, {"subject": less})["signed"]["paired"]
    assert support({"subject": dict(data[0], signed_blocked=True)}, {"subject": review})["current"] == 0
    with pytest.raises(DataQualityError):
        support({"subject": data[0]}, {"subject": dict(review, aliases=2)})


def test_even_one_missing_day_blocks_a_good_cover():
    data = source()
    data[2][CODE].remove(ordinal("20180414"))
    review = evaluate(*data)
    assert review["result"] == "partial_directory" and review["gaps"] == [["20180414", "20180414"]]
    assert review["evidence"]["supports"] and not review["supports"]
    data[2][CODE].clear()
    data[3][CODE].clear()
    assert evaluate(*data)["result"] == "uncovered"


@pytest.mark.parametrize("stamp", ["2018-04-15", "2018-04-16", "2017-10-02", "2016-01-01"])
def test_days_outside_the_window_or_not_after_period_end_are_excluded(stamp):
    data = source()
    item = posting(stamp)
    data[3][CODE] = {item[1]: item}
    result = evaluate(*data)
    assert result["result"] == "no_eligible" and not result["supports"]
    assert result["excluded"].get("same_day", 0) == int(stamp == "2018-04-15")


@pytest.mark.parametrize("label", ["2017\u5e74\u5e74\u5ea6\u62a5\u544a\u6458\u8981", "2017\u5e74\u5e74\u5ea6\u62a5\u544a\uff08\u5df2\u53d6\u6d88\uff09", "2017\u5e74\u5e74\u5ea6\u62a5\u544a\u6458\u8981\uff08\u4fee\u8ba2\uff09"])
def test_duplicate_and_marked_prior_papers_veto_even_a_valid_cover(label):
    data = source()
    item = posting("2018-03-25", label, 2)
    data[3][CODE][item[1]] = item
    assert evaluate(*data)["result"] == "conflict"


def test_a_shared_name_or_unverified_identity_never_supplies_the_code():
    data = source()
    data[-1][NAME].add(("600001", "different"))
    assert evaluate(*data)["result"] == "ambiguous_name"
    data = source()
    cover = next(iter(data[5].values()))
    cover.update(status="name_only", valid=False, printed=False)
    assert evaluate(*data)["result"] == "not_direct"
    cover.update(status="conflict")
    assert evaluate(*data)["result"] == "conflict"
    data[5].clear()
    assert evaluate(*data)["result"] == "missing_cover"


@pytest.mark.parametrize("change", [dict(name="b" * 64), dict(form="full")])
def test_different_printed_name_or_role_cannot_be_used(change):
    data = source()
    next(iter(data[5].values())).update(change)
    assert evaluate(*data)["result"] == "conflict"


@pytest.mark.parametrize("change", [dict(label="cancelled"), dict(label="revised"), dict(complete=False)])
def test_ineligible_subjects_have_no_lookup(change):
    data = source()
    data[0].update(change)
    result = evaluate(*data)
    assert not result["supports"] and "choices" not in result


def test_special_transition_is_independent_of_an_equal_organization():
    data = source()
    row = dict(data[0], code="601313")
    result = evaluate(row, {"601313": ORG}, {"601313": data[2][CODE]}, {}, {}, {}, {NAME: {("601313", ORG)}})
    assert result["special"] and result["result"] == "transition"


def test_fail_closed_on_a_changed_directory_or_wrong_organization():
    data = source()
    next(iter(data[4].values()))["kb"] = 99
    with pytest.raises(DataQualityError):
        evaluate(*data)
    data = source()
    next(iter(data[3][CODE].values()))[-1] = "other"
    with pytest.raises(DataQualityError):
        evaluate(*data)


def test_old_originals_and_missing_recent_anchors_remain_separate():
    data = source()
    row = dict(data[0], publisher="earlier", anchors=["old"])
    old = dict(row, period="20141231", stamp="20150330", publisher="direct", anchors=[])
    result = audited_links({"old": old, "new": row}, data[-1])
    assert result["new"]["recent"] == [] and result["new"]["support"] == ["old"]
    old.update(stamp="20180415")
    with pytest.raises(DataQualityError):
        audited_links({"old": old, "new": row}, data[-1])
