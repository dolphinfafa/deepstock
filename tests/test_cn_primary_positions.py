"""Separate scan support from new fields. Never replace an existing reading."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_primary_positions as review


def test_location_carries_original_flags_and_only_one_printed_page():
    doc = dict(value=None, notes=["issuer_name_only", "no_table"])
    item = dict(token="b"*64, location=[23, 24])
    result = review.amended(doc, item, None)
    assert result["notes"] == doc["notes"] and result["pages"] == [24]
    assert result["value"] == item["token"] and doc["value"] is None
    with pytest.raises(DataQualityError):
        review.amended(result, item, None)
    with pytest.raises(DataQualityError):
        review.amended(doc, dict(item, location=[]), None)


def test_primary_positions_reject_an_unbound_scan_list(tmp_path):
    with pytest.raises(DataQualityError):
        review.original_scans(tmp_path, {})
