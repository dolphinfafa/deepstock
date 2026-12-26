"""The supplemental read uses no SDK, no native request and no inference of normal status."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_risk_cache as risk


def test_boundary_is_not_a_historical_flag():
    rows = [("20140210", "2"), ("20150312", "0"), ("20161230", "1")]
    assert risk.state(rows, "20140209") == ("absent", "none")
    assert risk.state(rows, "20140210") == ("absent", "star_st")
    assert risk.state(rows, "20150312") == ("star_st", "zero_flag")
    assert risk.state(rows, "20150313") == ("zero_flag", "none")
    assert risk.state(rows, "20161230") == ("zero_flag", "st")
    assert risk.state(rows, "20170103") == ("st", "none")
    assert risk.state([], "20120401") == ("absent", "none")


def test_exclude_other_symbols_and_later_changes():
    lines = (b"000001.SZ,000001.SZ,20141201,2,\n"
             b"000002.SZ,000002.SZ,20150106,1,\n"
             b"000001.SZ,000001.SZ,20150107,0,\n")
    assert risk.dated(lines, {"000001.SZ"}, "20150106") == {"000001.SZ": [("20141201", "2")]}


@pytest.mark.parametrize("bad", ["000002.SZ,20141202,1,", "000001.SZ,20141130,2,", "000001.SZ,20141201,1,",
                                 "000001.SZ,20141232,2,", "000001.SZ,20150101,4,", "000001.SZ,20141205,2"])
def test_reject_ambiguity_and_bad_fields(bad):
    lines = ("000001.SZ,000001.SZ,20141201,2,\n000001.SZ," + bad).encode()
    with pytest.raises(DataQualityError):
        risk.dated(lines, {"000001.SZ"}, "20151231")


def test_totals_are_aggregated_without_returning_identifiers():
    request = dict(listing=[["000001.SZ", "20150105"]],
                   groups=[[["000001.SZ", "20150106", "20150107", "20150108"]]])
    with pytest.raises(DataQualityError):
        risk.report(request)
    result = risk.summarize(request, {"000001.SZ": [("20150107", "1")]})
    assert "000001" not in str(result) and "20150107" not in str(result)
    assert result["listing"]["pairs"] == {"absent_none": 1}
    start, = result["groups"]
    assert start["previous"]["previous"] == {"absent": 1}
    assert start["current"]["boundary"] == {"st": 1}
    assert start["following"]["previous"] == {"st": 1}
