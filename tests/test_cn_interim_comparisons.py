"""Dated issuer copies, statement fields and adjustment order without real panel inputs."""
from datetime import datetime, timezone, timedelta
import gzip
import json

import pytest

from deepstock.data.store import DataQualityError, digest
from scripts import report_cn_interim_comparisons as study


def test_titles_and_receipt_must_match_issuer_and_date():
    assert study.full_report("2019\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u5168\u6587\uff08\u66f4\u65b0\u540e\uff09", "20190930")
    for name in ["2019\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a", "2019\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u6b63\u6587", "2019\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u6458\u8981",
                 "2019\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\uff08\u82f1\u6587\uff09", "\u5173\u4e8e2019\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u7684\u66f4\u6b63"]:
        assert not study.full_report(name, "20190930")
    when = datetime(2019, 10, 30, tzinfo=timezone(timedelta(hours=8)))
    entry = ["111111", "finalpage/2019-10-30/123.PDF", "a", int(1000 * when.timestamp())]
    assert study.check_entry(entry, "111111", "20191030") == "20191030"
    with pytest.raises(DataQualityError):
        study.check_entry(entry, "222222")
    with pytest.raises(DataQualityError):
        study.check_entry(entry, "111111", "20191029")
    with pytest.raises(DataQualityError):
        study.check_entry(entry[:3] + [entry[3] - 1], "111111")


def test_empty_page_is_not_a_missing_archive_and_tampering_is_detected(tmp_path):
    d = tmp_path / "directory"
    d.mkdir()
    args = dict(category="", column="szse", isHLtitle="false", pageNum="1", pageSize="30", plate="",
                seDate="2012-04-26~2012-04-26", searchkey="", secid="", sortName="", sortType="",
                stock="000001,issuer", tabName="fulltext", trade="")
    f = d / (study.pin(args) + ".json.gz")
    f.write_bytes(gzip.compress(b'{"announcements":[],"totalAnnouncement":0}'))
    meta = dict(url=study.API, params=args, http=200, sha256=digest(f))
    f.with_suffix("").write_text(json.dumps(meta), encoding="ascii")
    files = study.directory(tmp_path)
    entries, receipts = study.readback(files, "000001", "20120426", "20120426", "")
    assert not entries and len(receipts) == 1
    with pytest.raises(DataQualityError):
        study.readback(files, "000001", "20120426", "20120427", "")
    f.write_bytes(gzip.compress(b"{}"))
    with pytest.raises(DataQualityError):
        study.directory(tmp_path)


def test_annual_summary_and_preannouncement_cannot_repair_a_late_original():
    check = study.later_annual(["20200702", "20200630"], ["20200630"], ["20200430"],
                               ["20200430", "20200529", "20200630", "20200731"])
    assert check == dict(initial="20200630", same=1, earlier=1, later=2)
    with pytest.raises(DataQualityError):
        study.later_annual(["20200630"], ["20200430"], ["20200420"], ["20200529"])


@pytest.mark.parametrize(("order", "cols"), [("\u8c03\u6574\u540e \u8c03\u6574\u524d", [0, 1, 2]), ("\u8c03\u6574\u524d \u8c03\u6574\u540e", [0, 2, 1])])
def test_before_and_after_attribution_requires_the_printed_order(order, cols):
    pages = ["\u5355\u4f4d\uff1a\u5143 \u672c\u62a5\u544a\u671f \u4e0a\u5e74\u540c\u671f\n" + order + "\n\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6 2,345.67 8,765.43 -4,567.89"]
    assert study.classify(pages, 1, 3, cols, "20180331", True) == "explicit_adjustment"
    assert study.classify(pages, 1, 3, [0] + cols[1:][::-1], "20180331", True) == "label_only"
    changed = [v if v != 2 else -1 for v in cols]
    assert study.classify(pages, 1, 3, changed, "20180331", True) == "different_before"
    for replacement in ["\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca\u7684\u51c0\u5229\u6da6", "\u7efc\u5408\u6536\u76ca\u603b\u989d", "\u5c11\u6570\u80a1\u4e1c\u51c0\u5229\u6da6"]:
        wrong = [pages[0].replace("\u51c0\u5229\u6da6", replacement)]
        assert not study.classify(wrong, 1, 3, cols, "20180331", True)


def test_quarterly_parent_only_and_ytd_columns_stay_separate():
    group = "\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868 \u5355\u4f4d\uff1a\u5143 \u672c\u671f\u91d1\u989d \u4e0a\u671f\u91d1\u989d\n\u9879\u76ee \u5408\u5e76 \u6bcd\u516c\u53f8 \u5408\u5e76 \u6bcd\u516c\u53f8"
    assert study.attested_layout(study.norm(group), "20110930") == (0, 2, 4)
    four = "\u5408\u5e76\u5229\u6da6\u8868 \u5355\u4f4d\uff1a\u5143 \u672c\u671f\u91d1\u989d \u4e0a\u671f\u91d1\u989d 7-9\u6708 7-9\u6708 \u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b 1-9\u6708 1-9\u6708"
    assert study.attested_layout(study.norm(four), "20170930") == (2, 3, 4)
    assert study.attested_layout("\u6bcd\u516c\u53f8\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868\u5355\u4f4d:\u5143\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d", "20170930") is None
    assert study.attested_layout("\u5408\u5e76\u672c\u62a5\u544a\u671f\u5229\u6da6\u8868\u5355\u4f4d:\u5143\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d", "20170930") is None
    assert study.attested_layout("\u5408\u5e76\u5229\u6da6\u8868\u5355\u4f4d:\u4e07\u5143\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d", "20170331") is None
    pages = [four, "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\n\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6 2,233.44 -3,344.55 1,222.33 5,444.33"]
    assert study.classify(pages, 2, 2, [-1, -1, 0, 1], "20170930", True) == "consolidated"
    assert study.classify(pages, 2, 2, [0, 1, -1, -1], "20170930", True) == "label_only"


def test_amount_in_total_row_with_blank_attribution_is_not_parent_income():
    claim = ["a", "20170331", "d", study.amount(999999), "e", study.amount(222233),
             "20180331", study.amount(-111122)]
    pages = ["\u5408\u5e76\u5229\u6da6\u8868 \u5355\u4f4d\uff1a\u5143 \u672c\u671f\u91d1\u989d \u4e0a\u671f\u91d1\u989d\n\u4e94\u3001\u51c0\u5229\u6da6 -1,111.22 2,222.33\n\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"]
    assert study.describe(pages, claim, True)["status"] == "same_row"
    assert study.describe([pages[0].replace("-1,111", "1,111")], claim, True)["status"] == "token"
    assert study.describe([pages[0].replace("\u4e94\u3001\u51c0\u5229\u6da6", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6")],
                          claim, True)["status"] == "consolidated"
    with pytest.raises(DataQualityError):
        study.describe(pages, claim[:-1] + [claim[3]], True)


def test_revised_prior_report_enters_before_the_new_comparative_only_on_its_own_clock():
    prior = dict(day="20181030", title="unmarked", status="consolidated")
    revised = dict(day="20190828", title="revised", status="unmatched", correction=[[3, 5]])
    later = dict(day="20191030", title="unmarked", status="consolidated")
    copies = [prior, revised]
    assert study.active(copies, "20190828") == [prior]
    assert study.active(copies, "20190829") == [revised]
    assert study.outcome(copies, [later], "20191030") == "unavailable"
    assert study.outcome(copies, [later], "20191031") == "corrected_prior"
    assert study.outcome([prior], [later, dict(later, title="cancelled")], "20191031") == "competing"
    assert study.outcome([prior], [dict(later, title="cancelled")], "20191031") == "cancelled"
    assert study.outcome([dict(prior, status="rounded_ipo")], [later], "20191031") == "rounded_ipo"
