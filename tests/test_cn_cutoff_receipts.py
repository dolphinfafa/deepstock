"""A captured version on the correct date may still be later than the specified local boundary."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_cutoff_receipts import compare


def test_timed_receipts_compare_against_the_defined_instant():
    days = ("20191231", "20200102")
    assert compare(*days, "2019-12-31T07:00:00+00:00") == "by_close"
    assert compare(*days, "2019-12-31T15:00:00.000001+08:00") == "between"
    assert compare(*days, "2020-01-01T12:00:00+00:00") == "between"
    assert compare(*days, "2020-01-02T01:30:00+00:00") == "at_or_after_open"
    assert compare(*days, "2026-12-24T05:30:00+00:00") == "at_or_after_open"


def test_no_naive_clock_or_reversed_session():
    for left, right, when in [("20200102", "20191231", "2020-01-02T02:00:00Z"),
                              ("20191231", "20200102", "2019-12-31T15:01:00"),
                              ("20191231", "20200102", "2019-12-30T15:59:59Z")]:
        with pytest.raises(DataQualityError):
            compare(left, right, when)
