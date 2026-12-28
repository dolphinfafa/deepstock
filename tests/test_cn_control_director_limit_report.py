"""Count original and supplemental evidence separately."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_control_director_limit as check


def test_later_clock_and_precision_specific_match():
    sources = dict(x=dict(day="20140419", markers="1"), y=dict(day="20140307", markers="2"))
    values = dict(x=dict(first="out", second="out", wide="edge"),
                  y=dict(first="in", second="out", wide="out"))
    hits = check.compare("20140311", sources, values, "2")
    assert hits["x"]["timing"] == "later" and hits["y"]["exact"]
    report = check.stats([dict(tests=hits)])
    assert report["wide"]["common"] == ["x"] and not report["second"]["days"]
    assert report["edge"] == 1 and report["exact"]["common"] == ["y"]
    with pytest.raises(DataQualityError):
        check.compare("20140311", sources, {}, "2")
