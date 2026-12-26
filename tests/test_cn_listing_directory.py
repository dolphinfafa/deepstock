"""Earlier issuer evidence and listing histories must not change the historical calendar."""
from datetime import datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_listing_directory as dates


def entry(*, when="2007-04-12", **kw):
    d = datetime.fromisoformat(when).replace(tzinfo=timezone(timedelta(hours=8)))
    return dict(dict(secCode="000999", orgId="g123", announcementTime=int(d.timestamp()) * 1000,
                     announcementTitle="Listing suspension", adjunctUrl="finalpage/2007-04-12/117.PDF",
                     adjunctSize=23), **kw)


def test_original_population_is_immutable_and_study_bounds_do_not_create_events():
    spells = dates.intervals()
    windows = dates.schedule(spells)
    assert len(spells) == 74 and len(windows) == len(set(windows.values())) == 165
    assert sum(key == "warm" for _, key in windows) == 26
    assert sum(key == "stop" for _, key in windows) == 65
    for (i, kind), (code, start, stop) in windows.items():
        assert code == spells[i][0][:6] and start <= stop <= "20201231"
        if kind == "stop":
            assert spells[i][3] != "coverage_limit"
        if kind == "warm":
            assert spells[i][1] < "20100101" and start == "20100101" and stop == "20100515"
    with pytest.raises(DataQualityError):
        dates.schedule([("000999.SZ", "20200901", "20210101", "resumption")])


def test_dates_exclude_filenames_that_disagree_or_have_no_dated_document():
    def classify(**kwargs):
        return dates.publication(entry(**kwargs), "000999", "g123", "20070401", "20070430")[-2:]
    assert classify() == ["20070412", "dated"]
    assert classify(when="2007-04-13") == ["20070413", "conflict"]
    assert classify(adjunctUrl="finalpage/2007-04-12/metadata.js")[-1] == "metadata"
    for kw in (dict(secCode="000001"), dict(orgId="other"), dict(when="2007-05-01")):
        with pytest.raises(DataQualityError):
            classify(**kw)


def test_unbounded_global_search_and_incomplete_pages_are_refused(monkeypatch, tmp_path):
    for start, stop in (("20130104", "20130105"), ("20130103", "20130103"), ("20210101", "20210101")):
        with pytest.raises(DataQualityError):
            dates.params("", "", start, stop, 1)
    assert dates.params("", "", "20130104", "20130104", 1)["stock"] == ""
    for size, rows in ((2, [entry()]), (2, [entry(), entry()]), (3001, [])):
        monkeypatch.setattr(dates, "read_page", lambda *_: (dict(totalAnnouncement=size, announcements=rows), "key"))
        with pytest.raises(DataQualityError):
            dates.window(tmp_path, "000999", "g123", "20070401", "20070430", None)
