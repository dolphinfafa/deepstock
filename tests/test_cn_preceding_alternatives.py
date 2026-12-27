"""Classify only the exact issuer and date, with no use of another period or a summary."""
from datetime import datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_preceding_alternatives as earlier


def entry(title):
    t = datetime(2020, 4, 28, tzinfo=timezone(timedelta(hours=8)))
    return ["000001", "finalpage/2020-04-28/311.PDF", title, int(t.timestamp()) * 1000, 333, "issuer"]


@pytest.mark.parametrize("title, expected", [
    ("2019\u5e74\u5e74\u5ea6\u62a5\u544a", "different_year"),
    ("2020\u5e74\u534a\u5e74\u5ea6\u62a5\u544a", "different_period"),
    ("2020\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u6b63\u6587", "abridged"),
    ("2020\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u6458\u8981", "abridged"),
    ("\u5173\u4e8e\u66f4\u6b63\u7684\u516c\u544a", "unclassified"),
])
def test_other_titles_do_not_supply_a_statement(title, expected):
    row = entry(title)
    assert earlier.alternative(row, "000001", "20200331", "20200428")[1] == expected


def test_overlooked_exact_report_or_wrong_date_stops_the_review():
    with pytest.raises(DataQualityError):
        earlier.alternative(entry("2020\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u5168\u6587"), "000001", "20200331", "20200428")
    with pytest.raises(DataQualityError):
        earlier.alternative(entry("2020\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u6458\u8981"), "000001", "20200331", "20200429")


def test_same_term_keeps_all_uses_but_only_one_copy_of_the_directory():
    detail = ["20200331", "20200428", "d" * 64, "absent", []]
    rows = [["000001.SZ", day, "", "", "", {"current": detail}] for day in ("20200529", "20200630")]
    event = entry("2019\u5e74\u5e74\u5ea6\u62a5\u544a")
    result, = earlier.locate(rows, {"000001": {event[1]: event}})
    assert len(result["uses"]) == 2 and len(result["alternatives"]) == 1
    detail[-1].append(event[1])
    with pytest.raises(DataQualityError):
        earlier.locate(rows, {"000001": {}})

def test_separate_all_category_finding_never_erases_the_revision_flag():
    from scripts.report_cn_preceding_dates import classify, review

    amended = entry("2020\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a(\u4fee\u8ba2\u7a3f)") + ["20200428", "dated"]
    assert classify(amended, "20200331", {}) == "report_revised"
    assert classify(amended[:-1] + ["conflict"], "20200331", {}) == "conflict"
    header = entry("\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u516c\u544a") + ["20200428", "dated"]
    assert classify(header, "20200331", {}) == "correction"
    initial = [header[1], "different_year", earlier.pin(header[:6])]
    assert classify(header, "20200331", {header[1]: initial[-1]}) == "periodic"
    row = ["000001", "20200331", "20200428", [], [initial], [header]]
    with pytest.raises(DataQualityError):
        review([[*row[:-1], []]])
    with pytest.raises(DataQualityError):
        review([[*row[:-1], [amended]]])
    with pytest.raises(DataQualityError):
        review([[*row[:-1], [header, header]]])
