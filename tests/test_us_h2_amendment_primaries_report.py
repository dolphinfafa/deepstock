"""A different primary must retain both observations."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import report_us_h2_amendment_primaries as pair


def test_same_day_different_prior():
    base = dict(same=True, item={"period": "different"}, all={"period_extended": "different"})
    record = dict(initial={"primary": "a"}, candidate={"primary": "b"}, same_day=True, distinct=2)
    assert pair.classify(base, record)["other"]
    for changed in [dict(record, distinct=1), dict(record, same_day=False), dict(record, initial=record["candidate"])]:
        with pytest.raises(DataQualityError):
            pair.classify(base, changed)
