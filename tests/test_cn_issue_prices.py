"""Read dates and units independently of quoted prices and retain exceptions."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_issue_prices as study
from scripts.report_cn_issue_offers import pick


EXAMPLE = "\u9996\u6b21\u516c\u5f00\u53d1\u884cA\u80a1\u80a1\u7968\n\u80a1\u7968\u4ee3\u7801:002479\n\u4e0a\u5e02\u65f6\u95f4:2011\u5e741\u670818\u65e5\n"
RECORD = dict(day="20110118", issue_fen=1680)


def read(price="", head=EXAMPLE):
    return study.title_record([head + price], "002479")


def check(view, second=None, kind="ipo", record=RECORD):
    return study.classify(kind, [view, second or view], record)


def test_price_and_listing_role_must_be_unambiguous():
    v = read("\u53d1\u884c\u4ef7\u683c\u4e3a\u4eba\u6c11\u5e0116.80\u5143/\u80a1")
    assert check(v)["full"]
    assert check(v, kind="cancelled")["amount"] == "agree"
    assert not check(v, kind="cancelled")["full"]
    assert check(v, record=dict(RECORD, issue_fen=None))["amount"] == "issuer_only"
    assert check(v, read("\u53d1\u884c\u4ef7:16.8\u5143"))["amount"] == "one_reading"
    assert check(v, read("\u53d1\u884c\u4ef7:16.81\u5143/\u80a1"))["amount"] == "different_values"
    assert check(read("\u53d1\u884c\u4ef7:16.81\u5143/\u80a1"))["amount"] == "different"
    assert check(read("\u53d1\u884c\u4ef7:16.8\u5143"))["amount"] == "missing_unit"
    assert check(read("\u6bcf\u80a1\u53d1\u884c\u4ef7:16.80\u5143"))["full"]
    for line in ("\u53d1\u884c\u4ef7\u683c:16.80/\u80a1", "\u53d1\u884c\u4ef7:16.800\u5143/\u80a1", "\u6700\u4f4e\u53d1\u884c\u4ef7:16.8\u5143/\u80a1", "H\u80a1\u53d1\u884c\u4ef716.8\u5143/\u80a1",
                 "\u53d1\u884c\u4ef7:16.8\u4e07\u5143", "\u9884\u8ba1\u4e0d\u4f4e\u4e8e\u53d1\u884c\u4ef7\u683c16.8\u5143/\u80a1"):
        assert check(read(line))["amount"] == "missing"


def test_cross_page_date_and_code_ambiguity():
    good = read("\u53d1\u884c\u4ef7\u683c\u4e3a16.80\u5143/\u80a1")
    conflict = read("\u81ea2011\u5e741\u670818\u65e5\u8d77\u4e0a\u5e02\u4ea4\u6613\u3002\u53d1\u884c\u4ef7\u683c\u4e3a16.80\u5143/\u80a1", EXAMPLE.replace("2011", "2010"))
    assert check(good, conflict)["date"] == "conflict"
    assert not check(good, conflict)["full"]
    assert check(good, read("", EXAMPLE.replace("\u4e0a\u5e02\u65f6\u95f4", "\u767b\u8bb0\u65f6\u95f4")))["date"] == "single"
    for new in ("0024790", "0002479", "002482"):
        assert not check(good, read("", EXAMPLE.replace("002479", new)))["full"]
    assert not check(good, read("\u53d1\u884c\u4ef7\u683c\u4e3a16.80\u5143/\u80a1", EXAMPLE.replace("\u80a1\u7968\u4ee3\u7801", "\u8ba4\u8d2d\u4ee3\u7801")))["full"]
    with pytest.raises(DataQualityError):
        study.classify("ipo", [], RECORD)


def test_other_transactions_and_versions():
    for name, kind in [("\u5438\u6536\u5408\u5e76", "merger"), ("\u5206\u7acb", "separation"), ("\u91cd\u65b0\u4e0a\u5e02", "relisting")]:
        v = read("\u6bcf\u80a1\u53d1\u884c\u4ef718.20\u5143", EXAMPLE.replace("\u9996\u6b21\u516c\u5f00\u53d1\u884c", name))
        assert study.term_of(name + "\u4e0a\u5e02\u516c\u544a\u4e66", "") == kind
        assert check(v, kind=kind)["amount"] == "special"
        assert check(v, kind=kind)["full"]
        assert not check(v)["full"]
    assert study.term_of("\u80a1\u7968\u4e0a\u5e02\u516c\u544a\u4e66", "601200") == "merger_separation"
    assert study.term_of("\u9996\u6b21\u516c\u5f00\u53d1\u884c\u80a1\u7968\u4e0a\u5e02\u516c\u544a\u4e66(\u5df2\u53d6\u6d88)", "") == "cancelled"
    assert study.term_of("\u9996\u6b21\u516c\u5f00\u53d1\u884c\u80a1\u7968\u4e0a\u5e02\u516c\u544a\u4e66\u4e4b\u8865\u5145\u516c\u544a", "") == "supplement"
    row = ["000001", "file", "\u9996\u6b21\u516c\u5f00\u53d1\u884c\u80a1\u7968\u4e0a\u5e02\u516c\u544a\u4e66"]
    with pytest.raises(DataQualityError):
        study.main_records({"000001"}, {"issuers": {"000001": [row, row]}}, {})


def test_offer_titles_issuer_and_size():
    item = ["000001", "path", "\u9996\u6b21\u516c\u5f00\u53d1\u884c\u80a1\u7968\u7f51\u4e0b\u914d\u552e\u7ed3\u679c\u516c\u544a", 0, 120]
    sponsor = ["000001", "other", "\u4e0a\u5e02\u4fdd\u8350\u4e66", 0, 120]
    assert pick({("000001", ""): [item, sponsor]}) == {"path": item}
    for code, records in [("000002", [item]), ("000001", [item, item]), ("000001", [item[:-1] + [5000]])]:
        with pytest.raises(DataQualityError):
            pick({(code, ""): records})


def test_issuer_code_and_printed_identification_are_separate():
    v = study.title_record([EXAMPLE.replace("002479", "601777") + "\u53d1\u884c\u4ef7:16.80\u5143/\u80a1"], "601777")
    companies = {"601777": dict(RECORD, state="exact", direction="inside")}
    groups = {"601777": dict(kind="ipo", versions=["a", "b"], updated=False)}
    paper = dict(native=[v, v], digest="123", publication="20110117")
    reports = {"a": paper, "b": paper}
    rows = study.assessment(companies, groups, reports)
    assert rows[0]["code"] == "601777" and rows[0]["identifier"] == "both"
    assert study.profile(rows)["identifiers"] == {"both": 1}
    with pytest.raises(DataQualityError):
        study.assessment(companies, groups, dict(reports, b=dict(paper, digest="456")))
    with pytest.raises(DataQualityError):
        study.assessment(companies, groups, dict(reports, a=dict(paper, publication="20110119")))
