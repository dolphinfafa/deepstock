"""Only a verified current column in the same dated question can add amount support."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_primary_excerpts import compare


def witness(period="20190930", kind="current", value="same"):
    return dict(evidence="source", fields=dict(value=value, period=period, kind=kind))


def test_current_match_requires_its_original_day_and_report():
    item = dict(period="20190930", stamp="20191001", token="same", paths=["full.pdf"])
    assert compare(item, witness())["additional"]
    assert not compare(item, witness(value="other"))["additional"]
    assert compare(item, None)["status"] == "no_excerpt"
    for bad in [dict(item, stamp="20190930"), dict(item, paths=[]), dict(item, period="20180930")]:
        with pytest.raises(DataQualityError):
            compare(bad, witness())


def test_an_adjusted_or_unadjusted_comparison_cannot_count_as_current():
    item = dict(period="20180930", stamp="20191001", token="same", paths=[])
    assert not compare(item, witness(kind="comparative"))["additional"]
    reading = dict(witness(kind="adjusted_comparative"), columns={"separate": True})
    assert compare(item, reading)["status"] == "adjusted_comparative_agreement"
    assert not compare(item, reading)["additional"]
    with pytest.raises(DataQualityError):
        compare(item, dict(reading, columns={"separate": False}))
    with pytest.raises(DataQualityError):
        compare(item, witness(kind="unknown"))
