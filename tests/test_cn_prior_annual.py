"""Annual headings, four standalone quarters, exact arithmetic and provider dates."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_prior_documents as capture
from scripts import cn_prior_annual_fields as fields
from scripts import report_cn_prior_annual_inventory as inventory
from scripts import report_cn_prior_readings as readings
from scripts.cn_prior_sample import days, results
from scripts.report_cn_correction_evidence import amount

TITLE = "\u6d4b\u8bd5\u79d1\u6280\u80a1\u4efd\u6709\u9650\u516c\u53f82018\u5e74\u5e74\u5ea6\u62a5\u544a\n\u80a1\u7968\u4ee3\u7801:000001"
FIN = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
FIRST = "\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e\u548c\u8d22\u52a1\u6307\u6807\n\u5355\u4f4d:\u5143\n2018\u5e74 2017\u5e74 2016\u5e74\n" + FIN + " 20,000.00 22,500.00 23,000.00"
STATEMENT = "\u5408\u5e76\u5229\u6da6\u8868\n\u5355\u4f4d:\u5143\n\u9879\u76ee \u672c\u671f\u53d1\u751f\u989d \u4e0a\u671f\u53d1\u751f\u989d\n\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6 20,000.00 22,500.00"
PARTS = "\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6307\u6807\n\u5355\u4f4d:\u5143\n\u7b2c\u4e00\u5b63\u5ea6 \u7b2c\u4e8c\u5b63\u5ea6 \u7b2c\u4e09\u5b63\u5ea6 \u7b2c\u56db\u5b63\u5ea6\n" + FIN + " -5,000.01 12,000.00 10,000.01 3,000.00"


def check(quarters=PARTS, statement=STATEMENT, title=TITLE, second=None, changed=None):
    fixture = [title, FIRST, quarters, statement]
    data = dict(source="input", pages={"pdfium": fixture, "pypdf": second if second else fixture},
                issues={"pdfium": [], "pypdf": changed or []})
    return fields.document(data, "000001", "20181231", "verified")


def test_annual_standalone_quarters_have_signed_fen_and_do_not_use_a_future_filing():
    r = check()
    assert r["status"] == "direct"
    assert r["common"] == [[2, "summary", amount(2000000)], [4, "statement", amount(2000000)]]
    assert r["quarters"][0][5:] == [amount(v) for v in (-500001, 699999, 1700000, 2000000)]
    assert r["checked_sum"] and r["balanced"]
    other = check(PARTS.replace("5,000.01", "5,000.02"))
    assert other["checked_sum"] and not other["balanced"]
    assert check(statement=STATEMENT.replace("20,000.00", "20,000.01"))["conflict"] == [True]
    assert check(statement=STATEMENT.replace("\u5408\u5e76", "\u6bcd\u516c\u53f8"))["common"] == [r["common"][0]]


@pytest.mark.parametrize("needle,replacement", [
    ("\u7b2c\u4e09\u5b63\u5ea6", "\u7b2c\u4e8c\u5b63\u5ea6"), ("\u7b2c\u4e8c\u5b63\u5ea6", "\u7b2c\u4e8c\u5b63\u5ea6(1-6\u6708)"), ("\u5355\u4f4d:\u5143", "\u5355\u4f4d:\u4e07\u5143"),
    ("\u5206\u5b63\u5ea6", "\u7d2f\u8ba1\u5206\u5b63\u5ea6"), ("\u7b2c\u56db\u5b63\u5ea6", "\u7b2c\u56db\u5b63\u5ea6\u7d2f\u8ba1"), (FIN, "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u975e\u51c0\u5229\u6da6"),
    ("-5,000.01", "(5,000.01)"), ("-5,000.01", "- 5,000.01"), ("-5,000.01", "5,000.015"),
    ("-5,000.01", "5,000.01%"), ("3,000.00", "0 3,000.00"), ("\u5206\u5b63\u5ea6", "\u672a\u77e5"),
])
def test_ineligible_quarterly_tables(needle, replacement):
    assert not check(PARTS.replace(needle, replacement))["quarters"]


def test_conflicting_quarters_in_one_reader_or_missing_pages_never_balance():
    conflict = check(second=[TITLE, FIRST, PARTS, STATEMENT, PARTS.replace("3,000.00", "6,000.00")])
    assert conflict["competing"] and not conflict["checked_sum"]
    bad = check(changed=[[1, "Error"]])
    assert not bad["complete"] and not bad["common"]
    assert not check(second=[TITLE, FIRST, "", STATEMENT])["quarters"]
    assert check(title=TITLE.replace("2018", "2017"))["status"] == "conflict"


def test_annual_scope_excludes_any_interim():
    key = "finalpage/2019-04-30/123.PDF"
    packet = {key: ["20181231", "000001", 26000]}
    with pytest.MonkeyPatch.context() as m:
        m.setattr(capture, "Y_ADDITIONAL", capture.pin(packet))
        capture.check_inputs(packet, capture.Y_ADDITIONAL)
        with pytest.raises(DataQualityError):
            capture.check_inputs(packet)
        for p, size in (("20180630", 100), ("20191231", 200), ("20181231", 33500)):
            bad = {key: [p, "000001", size]}
            m.setattr(capture, "Y_ADDITIONAL", capture.pin(bad))
            with pytest.raises(DataQualityError):
                capture.check_inputs(bad, capture.Y_ADDITIONAL)


def test_exact_clock_and_conservation_of_variable_observations():
    stamps = {"20190301": ["a"], "20190415": ["c", "b"], "20190422": ["d"], "20190430": ["e"]}
    first = days(stamps, "20190415", "20190422")
    assert first["own"] == first["latest"] == ["b", "c"] and not first["revisions"]
    last = days(stamps, "20190415", "20190430")
    assert last["latest"] == ["d"] and last["first"] == ["a"] and last["revisions"] == ["d"]
    assert days(stamps, "20190228", "20190301")["dates"] == []
    with pytest.raises(DataQualityError):
        days(stamps, "20190301", "20190301")
    summary = results([dict(item=["k"] * 6 + [str(i)], flag=i < 2) for i in range(3)], ["flag"])
    assert summary["count"] == 1 and summary["uses"] == 3 and summary["fields"]["flag"]["pairs"] == {"varies": 1}


def test_legacy_receipt_timestamp_and_annual_identity():
    stamp = "2026-12-25T00:00:00+00:00"
    assert readings.receipt_time(dict(seen=stamp)) == readings.receipt_time(dict(received_at=stamp))
    for meta in ({}, {"seen": stamp, "received_at": stamp.replace("25", "26")}, {"seen": "2026-12-25"}):
        with pytest.raises((DataQualityError, ValueError)):
            readings.receipt_time(meta)
    r = dict(item=["000001.SZ", "20180331", "", "", "", "", "20190531"],
             intervening=[["20190410", [["1", "a" * 64]]]], annual_comparison=[])
    assert inventory.annual(r)[:3] == ("000001", "20181231", "20190410")
    second = deepcopy(r)
    second["annual_comparison"].append(["20190520", []])
    with pytest.raises(DataQualityError):
        inventory.annual(second)
