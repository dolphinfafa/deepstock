"""Issuer-specific intervals and publication checks."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_control_next_balances as comparisons
from scripts.cn_control_fixed_balances import CODE, intervals


def test_markers_cannot_cross_issuers():
    check = comparisons.comparisons
    values = (1000, 1000), (1000, 100000)
    markers = intervals(1000000, code="002357")
    assert intervals(1000000) == intervals(1000000, code=CODE)
    assert check(*values, {"test": markers}, code="002357")["test"] == dict.fromkeys(comparisons.RATES, "in")
    with pytest.raises(DataQualityError):
        check(*values, {"test": markers}, code="002358")
    with pytest.raises(DataQualityError):
        intervals(1000000, code="002357.SZ")


@pytest.mark.parametrize("day,time,stage", [
    ("20150422", "later", "pre_event"), ("20150423", "same_day", "pre_event"),
    ("20150430", "earlier", "on_event"), ("20150501", "earlier", "post_event"),
])
def test_disclosure_and_listing(day, time, stage):
    assert comparisons.clock(day, dict(day="20150423", effective="20150430")) == [time, stage]


def test_earliest_publication_retains_all_other_hits():
    entry = dict(first={"a": ["later"], "b": ["earlier"]}, second={"a": ["later"]}, wide={})
    row = dict(exact=[], matches=entry, previous=dict.fromkeys(entry, False), edges=dict.fromkeys(entry, []))
    summary = comparisons.stats([row, dict(day="x", status="missing")])
    assert summary["first_earlier"] == summary["second_later"] == summary["other"] == 1
    assert summary["first_later"] == 0
