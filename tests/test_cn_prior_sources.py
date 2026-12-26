"""Synthetic report identities, split clocks, revision markers and ties."""
from datetime import datetime, timedelta, timezone
import gzip
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_prior_directory as directory
from scripts import report_cn_prior_sources as study

CODE = "000001.SZ"
PRIOR, YEAR, CURRENT = "20180331", "20181231", "20190331"
DAY = "20190420"
CUT = "20190430"
ROW = [CODE, PRIOR, "20180422", "old", DAY, "new", CUT, "interim", CURRENT, DAY, "previously_available"]
SIGNS = {"old": 1, "year": 1, "current": -1, "new": -1, "earlier": 1, "revised": -1}
DATA = [
    (CODE, "1", PRIOR, "20180422", "old"),
    (CODE, "5", YEAR, "20190319", "year"),
    (CODE, "1", CURRENT, DAY, "current"),
    (CODE, "4", PRIOR, DAY, "new"),
]
MARKS = {(CODE, PRIOR, DAY): [["0", DAY, "new"]]}


def check(extra=(), row=ROW, marks=MARKS):
    return study.classify(row, study.index_versions(DATA + list(extra)), SIGNS, marks)


def test_active_date_preserves_intervening_and_simultaneous_releases():
    got = check([(CODE, "1", YEAR, DAY, "revised"), (CODE, "5", CURRENT, DAY, "current"),
                 (CODE, "1", PRIOR, CUT, "revised"), (CODE, "1", CURRENT, "20190502", "revised")])
    assert got["on_cutoff"] == ["prior"]
    assert got["coincident"] == [YEAR, CURRENT]
    a = got["attributes"]
    assert a["annual_dates"] == "revised" and a["annual_class"] == "1"
    assert a["annual_comparison"] == "absent" and a["current_class"] == "1+5"
    assert a["current_and_other"] and a["comparison_vs_annual"] == "same"
    assert a["state"] == "opposite" and a["cutoff_update"]
    assert len(got["current"]) == len(got["prior"]) == 1


def test_same_day_dispute_never_prefers_the_flag():
    row = list(ROW)
    row[5] = "?"
    for prior, other in (("0", "1"), ("1", "0")):
        marks = {(CODE, PRIOR, DAY): [[prior, DAY, "old"], [other, DAY, "new"]]}
        got = check([(CODE, "4", PRIOR, DAY, "old")], row, marks)["attributes"]
        assert got["matches_original"] == prior
        assert got["competing_signs"] and got["any_opposite"]
        assert got["state"] == "includes_prior" and not got["repeats"]
    with pytest.raises(DataQualityError):
        check([(CODE, "4", PRIOR, DAY, "old")], row)
    with pytest.raises(DataQualityError):
        check([(CODE, "4", PRIOR, DAY, "old")])


def test_sub_fen_preserved_and_marked_repeats_are_distinct():
    row = list(ROW)
    row[5] = "?"
    for token, expected in [("!", "precision_or_missing"), ("-", "precision_or_missing"),
                            ("earlier", "excludes_prior"), ("new", "opposite")]:
        marks = {(CODE, PRIOR, DAY): [["1", DAY, token], ["0", "20190419", "new"]]}
        got = check([(CODE, "4", PRIOR, DAY, token)], ROW if token == "new" else row, marks)["attributes"]
        assert got["state"] == expected and got["nominal"] == "multiple"
        assert got["repeats"] == (token == "new")
    with pytest.raises(DataQualityError):
        study.flag_state([["1", DAY, "x"], ["1", DAY, "y"]], DAY, [["4", "x"], ["4", "y"]], "x")


def test_comparison_timing_and_annual_basis_are_independent():
    row = list(ROW)
    row[6] = "20190531"
    row[9] = "20190502"
    history = [(CODE, "1", CURRENT, row[9], "revised"), (CODE, "4", YEAR, row[9], "new"),
               (CODE, "5", PRIOR, "20180412", "new")]
    first, last = check(history), check(history, row)
    assert first["attributes"]["annual_comparison"] == "absent"
    assert last["attributes"]["annual_comparison"] == "different"
    assert last["attributes"]["matching_earlier_version"]
    assert last["attributes"]["linkage"] == "other_current"
    summary = study.summarize([first, last])
    assert summary["all"]["months"]["clock"] == {"same": 1, "earlier": 1}
    assert summary["all"]["pairs"]["clock"] == {"varies": 1}
    with pytest.raises(DataQualityError):
        study.summarize([last, last])


def test_no_matching_release_unresolved_and_invalid_times():
    row = list(ROW)
    row[4] = "20190425"
    marks = {(CODE, PRIOR, row[4]): [["1", DAY, "new"]]}
    extra = [(CODE, "4", PRIOR, row[4], "new")]
    got = check(extra, row, marks)["attributes"]
    assert got["linkage"] == "no_release" and got["nominal"] == "different"
    assert got["comparison_dates"] == "multiple_same"
    got = check(extra + [(CODE, "1", YEAR, row[4], "revised")], row, marks)["attributes"]
    assert got["linkage"] == "other_period"
    for column, invalid in [(2, CUT), (4, CUT), (9, CUT), (7, "annual"), (8, "20190630")]:
        record = list(ROW)
        record[column] = invalid
        with pytest.raises(DataQualityError):
            check(row=record)
    with pytest.raises(DataQualityError):
        check([(CODE, "5", PRIOR, "20180422", "new")])


def test_directory_selection_scope_and_order():
    spans, days = directory.intervals([ROW])
    march = directory.PERIODS["0331"]
    assert spans == {"000001": ("20180401", CUT)}
    assert days == {"000001": {("20180422", march), (DAY, march)}}
    days["x"] = {("20180422", march)}
    assert directory.next_day(days, days, set()) == ("20180422", march)
    assert directory.next_day(days, days, days["x"]) == (DAY, march)
    args = directory.params("000001", "ABC", "20180401", CUT, directory.CATEGORIES, 1)
    assert args["stock"] == "000001,ABC"
    for a in [("", "", DAY, CUT, march, 1), ("000001", "", DAY, CUT, directory.CATEGORIES, 1),
              ("", "", DAY, DAY, march, 61), ("", "", DAY, DAY, directory.CATEGORIES, 1)]:
        with pytest.raises(DataQualityError):
            directory.params(*a)


def test_directory_receipts_fail_closed_on_missing_or_changed_page(tmp_path, monkeypatch):
    category = directory.PERIODS["0331"]
    day = "20190420"
    ref = datetime(2019, 4, 20, tzinfo=timezone(timedelta(hours=8)))
    row = dict(secCode="000001", adjunctUrl="finalpage/2019-04-20/1234.pdf",
               announcementTitle="Quarter", announcementTime=int(ref.timestamp() * 1000),
               adjunctSize=123, orgId="test")
    class Reply:
        url = directory.API
        status_code = 200
        content = json.dumps(dict(totalAnnouncement=1, announcements=[row])).encode()

        def json(self):
            return json.loads(self.content)

    class Client:
        def post(self, api, **kwargs):
            assert api == directory.API and kwargs["data"]["stock"] == "" and not kwargs["follow_redirects"]
            return Reply()

    monkeypatch.setattr(directory.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(directory.shutil, "disk_usage", lambda p: type("D", (), {"free": 14 * 2**30}))
    arguments = (tmp_path, "", "", day, day, category)
    with pytest.raises(DataQualityError):
        directory.window(*arguments)
    records, pages = directory.window(*arguments, Client())
    assert len(records) == len(pages) == 1 and directory.window(*arguments) == (records, pages)
    path = next(tmp_path.rglob("*.json.gz"))
    path.write_bytes(gzip.compress(b"{}"))
    with pytest.raises(DataQualityError):
        directory.window(*arguments, Client())
