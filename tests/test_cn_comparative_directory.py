"""Preserve issuer histories, day-index limits and the dated use of comparative columns."""
from datetime import datetime, timezone
from types import SimpleNamespace

import httpx
import pytest

from deepstock.data.store import DataQualityError
from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts import capture_cn_comparative_documents as capture
from scripts import cn_comparative_day as index
from scripts import cn_comparative_directory as directory
from scripts import cn_comparative_titles as titles

A, B = "a" * 64, "b" * 64


def filing(symbol, day, text, key):
    stamp = datetime.strptime(day, "%Y%m%d").replace(tzinfo=timezone.utc)
    path = "finalpage/" + stamp.date().isoformat() + "/" + str(key) + ".PDF"
    return {path: [symbol, path, text, int(stamp.timestamp()) * 1000, 45]}


def test_exchange_change_splits_inclusive_search_without_backdating():
    wanted = directory.historical_coverage({("001872", "20180930", "20181024", A): [
        ["20181228", "interim", "001872.SZ"]]})
    assert wanted["001872"] == {directory.ordinal(d) for d in ("20181226", "20181227", "20181228")}
    assert max(wanted["000022"]) + 1 == min(wanted["001872"])
    assert min(wanted["000022"]) == directory.ordinal("20181001")
    assert titles.directory_symbol("001872.SZ", "20181225") == "000022"
    assert titles.directory_symbol("001872.SZ", "20181226") == "001872"
    assert titles.directory_symbol("601360.SH", "20180221") == "601313"
    assert titles.directory_symbol("601360.SH", "20180228") == "601360"
    assert exchange_symbol("601360.SH", "20180221") == "601360.SH"
    for day in ["20170331", "20180222", "20180226", "20180227", "20190330"]:
        with pytest.raises(DataQualityError):
            titles.directory_symbol("601360.SH", day)


def test_local_reorganization_requires_original_code_and_exact_period():
    terms = {("601360", "20170630", "20170822", A): [["20180330", "interim", "601360.SH"]]}
    title = "2017\u5e74\u534a\u5e74\u5ea6\u62a5\u544a"
    papers = {"601313": filing("601313", "20170822", title, 1234)}
    series, origin, _ = titles.historical(terms, papers)
    assert series["601360", "20170630"][0][0] == "20170822"
    assert list(origin.values()) == [["601313", "20170630", "20170822", "unmarked", 45]]
    with pytest.raises(DataQualityError):
        titles.historical(terms, {"601360": filing("601360", "20170822", title, 1234)})
    with pytest.raises(DataQualityError):
        titles.historical(terms, {"601313": {}, "601360": filing("601360", "20170822", title, 1234)})
    with pytest.raises(DataQualityError):
        titles.historical(terms, {"601313": filing("601313", "20180301", title, 1234)})


def test_unregistered_path_and_title_overrides_are_rejected():
    with pytest.raises(DataQualityError, match="padded"):
        directory.entry_path({"announcementId": "62083343", "adjunctUrl": "finalpage/2013-01-30/62083343.PDF "})
    terms = {("600123", "20150930", "20160426", A): [["20160531", "current", "600123.SH"]]}
    papers = filing("600123", "20160426", "2016\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", 123456)
    key = next(iter(papers))
    assert not titles.historical(terms, {"600123": papers})[0]
    special = {("600123", key): ("2016\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", "20150930")}
    found, orig, _ = titles.historical(terms, {"600123": papers}, special)
    assert list(found) == [("600123", "20150930")] and orig[key][2] == "20160426"
    papers[key][2] += "\u53d8\u66f4"
    with pytest.raises(DataQualityError):
        titles.historical(terms, {"600123": papers}, special)
    row = papers.pop(key)
    row[1] = key.replace("123456", "../123456")
    with pytest.raises(DataQualityError):
        titles.historical(terms, {"600123": {row[1]: row}})


def test_two_independent_days_and_fixed_page_prefix_are_required(monkeypatch, tmp_path):
    calls = []
    def page(root, args, client):
        calls.append(args)
        assert client is None
        return None, A
    monkeypatch.setattr(index, "fetch_page", page)
    with pytest.raises(DataQualityError, match="initial day"):
        index.original_prefix(tmp_path)
    assert len(calls) == 30
    days = {d: dict(organization="org", full=(n == 0), rows=1) for n, d in enumerate(index.DAYS)}
    assert index.supported(days) is None
    days[index.DAYS[1]]["full"] = True
    assert index.supported(days) == "org"
    days[index.DAYS[-1]]["organization"] = "other"
    with pytest.raises(DataQualityError):
        index.supported(days)
    days.pop(index.DAYS[-1])
    with pytest.raises(DataQualityError):
        index.supported(days)


def test_request_and_document_plans_reject_guessing(monkeypatch, tmp_path):
    monkeypatch.setattr(index.shutil, "disk_usage", lambda root: SimpleNamespace(free=25 * 2**30))
    root = tmp_path / "directory"
    root.mkdir()
    for k in range(30):
        (root / (str(k) + ".json.gz")).touch()
    guard = index.guard(tmp_path, 100)
    request = httpx.Request("POST", directory.API)
    with pytest.raises(DataQualityError):
        guard(httpx.Request("GET", directory.API))
    with pytest.raises(DataQualityError):
        guard(httpx.Request("POST", "https://example.invalid"))
    guard(request)
    guard(request)
    with pytest.raises(DataQualityError):
        guard(request)
    with pytest.raises(DataQualityError):
        index.guard(tmp_path, index.MAX_PAGES - 30)(request)
    capture.check(capture.LARGE, "large")
    with pytest.raises(DataQualityError):
        capture.check(dict(list(capture.LARGE.items())[:1]), "large")
    with pytest.raises(DataQualityError):
        capture.ledger(tmp_path, "previous", fetch=True)
    with pytest.raises(DataQualityError):
        capture.ledger(tmp_path, "server", fetch=True)


def test_same_day_correction_excluded_and_two_roles_share_only_visible_paths():
    symbol, code, cut = "000001.SZ", "000001", "20191031"
    early, late = "20181026", "20191028"
    batch = {**filing(code, early, "2018\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", 1000),
             **filing(code, "20190410", "2018\u5e74\u5e74\u5ea6\u62a5\u544a", 1001),
             **filing(code, late, "2019\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", 1002),
             **filing(code, cut, "2019\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a(\u4fee\u8ba2\u7248)", 1003)}
    terms = {(code, "20180930", early, A): [[cut, "interim", symbol]],
             (code, "20181231", "20190410", A): [[cut, "annual", symbol]],
             (code, "20190930", late, B): [[cut, "comparison", symbol]],
             (code, "20190930", late, A): [[cut, "current", symbol]]}
    rows = [{"item": [symbol, "20180930", early, A, late, B, cut, "interim", "20190930", late, "1"]}]
    def inspect():
        return titles.chronology(rows, terms, {code: batch})
    result = inspect()
    assert sum(result["same_day"].values()) == 2 and len(result["titles"]) == 3
    assert result["records"][0][3] == "all_sole"
    uses = result["records"][0][-1]
    assert uses["current"][4] == uses["comparison"][4] == ["finalpage/2019-10-28/1002.PDF"]
    batch.update(filing(code, late, "2019\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", 1004))
    assert inspect()["states"]["multiple"] == 2
    terms[code, "20190930", late, A].append([cut, "comparison", symbol])
    with pytest.raises(DataQualityError):
        inspect()
