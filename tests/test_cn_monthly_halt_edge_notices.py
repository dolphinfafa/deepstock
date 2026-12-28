from pathlib import Path

import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_monthly_halt_edge_notices as review


CLAUSE = "\u520a\u767b"+review.WORDS+",2012-01-3109:30-10:30"


@pytest.mark.parametrize("suffix,valid", [("", True), ("\u505c\u724c", True), ("?", False), (";23", False)])
def test_full_announcement_only(suffix, valid):
    assert review.explicit(CLAUSE+suffix, "20120131") == valid
    assert not review.explicit(CLAUSE+suffix, "20120130")


def test_do_not_promote_headlines_or_durations():
    r = review.bulletin("000018.SZ", "20120131", [(CLAUSE, ""), ("", review.HOUR)])
    assert r["headline"] and not r["body"] and r["hour_mentions"] == 1 and not r["periods"]


def test_two_readers_validate_actual_date():
    key = ("600086.SH", "20130401")
    phrase = "600086"+review.terms("20130401")+review.ACTUAL[key][1]
    pages = {lib: [phrase] for lib in ("pypdf", "pdfium")}
    assert review.check_text(key, "20130402", "actual", pages, 1) == "start_1300"
    pages["pypdf"] = ["600086"]
    with pytest.raises(DataQualityError):
        review.check_text(key, "20130402", "actual", pages, 1)


def test_resumption_must_be_same_publication():
    pages = {lib: ["000585"+review.RESUME] for lib in ("pypdf", "pdfium")}
    assert review.check_text(("000585.SZ", "20120504"), "20120504", "resumed_1030", pages, 1) == "resume_1030"
    with pytest.raises(DataQualityError):
        review.check_text(("000585.SZ", "20120504"), "20120505", "resumed_1030", pages, 1)


def test_hash_precedes_lookup():
    with pytest.raises(DataQualityError):
        review.table(Path(__file__), "0"*64)
