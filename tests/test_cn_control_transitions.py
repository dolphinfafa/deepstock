"""New arithmetic evidence must preserve previous source status."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_control_transitions as check


def original():
    row = dict(day="20130301", different=True, readings={"current": {"first": "out"}})
    previous = dict(different=True, source=check.pin(row), details={
        k: dict(combined=k != "first", clock="later" if k == "second" else "unresolved") for k in check.RATES})
    return row, previous


def test_previous_fit_and_clock():
    row, earlier = original()
    fixed = dict(h1=dict(day="20120803", open="marker"))
    result = check.apply(row, earlier, check.EARLY, fixed,
                         {"h1": dict(first="edge", wide="in", second="in")}, "marker", "issued")
    assert result["details"]["first"]["added"] and result["details"]["first"]["edges"] == ["h1"]
    assert result["details"]["second"]["clock"] == "earlier"
    assert result["details"]["second"]["previous"] == "later"
    assert result["exact"] == ["h1"] and not result["both"]
    assert check.totals([result, {"status": "missing"}])["other"] == 1


def test_no_wrong_issuer_or_missing_fixed_cases():
    row, earlier = original()
    with pytest.raises(DataQualityError):
        check.apply(row, earlier, check.CODE, {}, {}, None, None)
    with pytest.raises(DataQualityError):
        check.apply(dict(row, different=False), earlier, "002564", {}, {}, None, None)
    with pytest.raises(DataQualityError):
        check.tests("002564", {}, {})
