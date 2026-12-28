"""Document time, listing and later basis changes must not collapse."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_control_availability import counts, timing


@pytest.mark.parametrize("day,expected", [
    ("20140306", "earlier"), ("20140307", "publication"), ("20140310", "pending"),
    ("20140311", "listing"), ("20140312", "basis_later_or_same"), ("20140419", "basis_later_or_same"),
    ("20140421", "window"), ("20140515", "subsequent"),
])
def test_distinct_dates(day, expected):
    assert timing(day, "20140307", "20140311", "20140419", "20140515") == expected


def test_inverted_dates():
    with pytest.raises(DataQualityError):
        timing("20140307", "20140311", "20140307", "20140419", "20140515")


def test_rates_counted_separately_from_share_equality():
    facts = dict(known=True, stage="listing", exact=False, rates=dict(first="edge", second="out", wide="in"))
    observations = [dict(status="gap"), dict(different=True, checks=dict(a=facts))]
    result = counts(dict(limits=dict(a=[]), observations=observations))["a"]["listing"]
    assert result["first_different"] == result["wide"] == result["edges"] == result["dates"] == 1
    assert result["exact"] == result["second"] == 0
