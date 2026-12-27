"""Do not silently equate an abbreviated quarterly original with a full report."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_interval_covers import earlier, form


def test_classify_body_and_annual_summary_independently():
    assert form(["2013\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u6b63\u6587"], "20130331") == "body"
    assert form(["2013\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u5168\u6587"], "20130930") == "full"
    assert form(["2013 \u5e74 \u5e74\u5ea6\u62a5\u544a\u6458\u8981"], "20131231") == "summary"
    assert form(["2013\u5e74\u534a\u5e74\u5ea6\u62a5\u544a"], "20130630") == "full"
    assert form(["2013\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u6458\u8981"], "20131231") == "ambiguous"
    assert form(["2013\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u5168\u6587", "2013\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u6458\u8981"], "20130630") == "ambiguous"


def test_missing_previously_held_inventory_stops(tmp_path):
    with pytest.raises(DataQualityError, match="prior archive"):
        earlier(tmp_path)
    assert not list(tmp_path.iterdir())
