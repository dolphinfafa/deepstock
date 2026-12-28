from datetime import datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError


from scripts.report_cn_monthly_listing_title_coverage import (
    MARK, assign, in_range, metadata_only, reconcile, stats,
)


def dates():
    date = datetime(2014, 6, 25, tzinfo=timezone(timedelta(hours=8)))
    return ["002726", MARK, "\u9996\u6b21\u516c\u5f00\u53d1\u884c\u80a1\u7968\u4e0a\u5e02\u516c\u544a\u4e66", int(date.timestamp()*1000)], dict(code="002726", day="20140626")


def test_known_script_is_metadata_only():
    row, listing = dates()
    assert in_range(row, listing) and metadata_only(row, listing)
    row[1] = "finalpage/2014-06-25/1200005490.PDF"
    assert not metadata_only(row, listing)


@pytest.mark.parametrize("idx,value", [(0, "002727"), (1, MARK+"s"), (2, "other"), (3, 1)])
def test_changed_metadata_stops(idx, value):
    row, item = dates()
    row[idx] = value
    with pytest.raises(DataQualityError):
        metadata_only(row, item)


@pytest.mark.parametrize("d,expected", [("13", False), ("14", True), ("26", True), ("27", False)])
def test_window_includes_first_day(d, expected):
    row, item = dates()
    row[1] = row[1].replace("-25/", "-"+d+"/")
    assert in_range(row, item) is expected


def paper():
    return dict(path="finalpage/2014-06-25/1200005490.PDF", title="tag", day="20140625", prior=True,
                cancelled=False, quantitative=None, receipt=None)


@pytest.mark.parametrize("change", [dict(day="20140624"), dict(prior=False), dict(path=MARK)])
def test_directory_provenance(change):
    row = paper()
    del row["quantitative"]
    with pytest.raises(DataQualityError):
        reconcile(dict(row, **change), dates()[1], [])


@pytest.mark.parametrize("server,second,host", [(None, None, None), ("a", None, "server"), ("a", "a", "server"),
                                                (None, "b", "quantitative")])
def test_reuse_has_priority(server, second, host):
    row = dict(paper(), quantitative=second)
    v = assign(row, {row["path"]: server})
    assert v["host"] == host and v["collect"] == (host is None)
    assert v["both"] == bool(server and second)
    measured = stats(dict(records=[dict(papers=[v])], queue=[v["path"]] if v["collect"] else []))
    assert measured["issuers"] == measured["missing"] == int(host is None)


@pytest.mark.parametrize("key", ["quantitative", "receipt"])
def test_unequal_prior_files(key):
    row = paper()
    row[key] = "a"
    with pytest.raises(DataQualityError):
        assign(row, {row["path"]: "b"})


@pytest.mark.parametrize("change", [dict(prior=False), dict(cancelled=True)])
def test_never_queue_day_of_or_withdrawn(change):
    assert not assign(dict(paper(), **change), {})["collect"]
