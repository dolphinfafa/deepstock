import json

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_advanced_notices as n
from scripts import report_cn_advanced_context as compare
from scripts import report_cn_advanced_notices as run


def test_listed_year_and_yuan_pair_kept_separate_from_per_share_values():
    pages = [""] * 14
    pages[0] = "601901 \u65b9\u6b63\u8bc1\u5238\u80a1\u4efd\u6709\u9650\u516c\u53f8 \u4e0a\u5e02\u516c\u544a\u4e66"
    pages[12] = ("2011\u5e741-6\u6708\u8d22\u52a1\u6570\u636e \u672a\u7ecf\u5ba1\u8ba1 \u516c\u53f8\u4e0a\u5e02\u540e\u4e0d\u518d\u62ab\u97322011\u5e74\u534a\u5e74\u62a5\n"
                 "\u9879\u76ee 2011\u5e741-6\u6708 2010\u5e741-6\u6708\n\u5229\u6da6\u603b\u989d(\u5143) 54,321.00 22,000.00\n"
                 "\u5f52\u5c5e\u4e8e\u53d1\u884c\u4eba\u80a1\u4e1c\u7684\u51c0\u5229\u6da6\n(\u5143) -32,250.00 11,321.00 -133.00%\n"
                 "\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca\u540e\u7684\u51c0\u5229\u6da6\n(\u5143) 123,456.78 21,345.67")
    positions, values = n.placement("59790400", pages)
    assert positions == [[13, 5]] and values == [n.amount(-3225000), n.amount(1132100)]
    for a, b in (("1-6\u6708", "1-3\u6708"), ("(\u5143)", "(\u4e07\u5143)"), ("-32,250.00", "(32,250.00)"),
                 ("\u672a\u7ecf\u5ba1\u8ba1", ""), ("2010\u5e74", "2012\u5e74")):
        altered = pages.copy()
        altered[12] = altered[12].replace(a, b)
        with pytest.raises(DataQualityError):
            n.placement("59790400", altered)


def test_placement_requires_both_annual_comparisons_on_the_two_logical_pages():
    pages = [""] * 336
    pages[0] = "\u9ad8\u65af\u8d1d\u5c14\u6570\u7801\u79d1\u6280\u80a1\u4efd\u6709\u9650\u516c\u53f8 \u62db\u80a1\u610f\u5411\u4e66"
    first = "\u5408\u5e76\u5229\u6da6\u8868\u4e3b\u8981\u6570\u636e\u5355\u4f4d:\u5143\u9879\u76ee2016\u5e741-9\u67082015\u5e741-9\u6708"
    row = n.PARENT + " -12,345.12 99,333.36"
    pages[23] = "\u76f8\u5173\u8d22\u52a1\u4fe1\u606f\u672a\u7ecf\u5ba1\u8ba1,\u4f46\u5df2\u7ecf\u4f1a\u8ba1\u5e08\u5ba1\u9605\n" + first + "\n" + row
    pages[334] = first
    pages[335] = "\u9879\u76ee2016\u5e741-9\u67082015\u5e741-9\u6708\n" + row
    refs, pair = n.placement("1203017880", pages)
    assert refs == [[24, 3], [336, 2]] and pair[0] == n.amount(-1234512)
    pages[335] = pages[335].replace("99,333.36", "99,333.39")
    with pytest.raises(DataQualityError):
        n.placement("1203017880", pages)


def test_direct_and_comparative_rows_cannot_be_inferred_from_a_scan():
    raw = dict(pages=dict(pdfium=[""], pypdf=[""]), issues=dict(pdfium=[], pypdf=[]))
    assert n.two_reads(raw, "1203017866")["topic"] == "no_native_text"
    raw["pages"]["pypdf"] = ["333"]
    with pytest.raises(DataQualityError):
        n.two_reads(raw, "1203017866")
    raw["pages"]["pypdf"] = [""]
    raw["issues"]["pdfium"] = [3]
    with pytest.raises(DataQualityError):
        n.two_reads(raw, "1203017866")


def test_quarterly_change_accounts_for_negative_amounts_and_separate_header_lines():
    pages = [""] * 7
    pages[0] = "002575 \u5e7f\u4e1c\u7fa4\u5174\u73a9\u5177\u80a1\u4efd\u6709\u9650\u516c\u53f8 \u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63"
    for pg, head, amounts in ((3, "2019\u5e74\u534a\u5e74\u5ea6\u5408\u5e76\u5229\u6da6\u8868", "-24,000.00 -34,000.00 -10,000.00"),
                              (6, "2019\u5e74\u4e09\u5b63\u5ea6\u5408\u5e76\u672c\u62a5\u544a\u671f\u5229\u6da6\u8868", "14,000.00 -16,000.00 -30,000.00"),
                              (7, "2019\u5e74\u4e09\u5b63\u5ea6\u5408\u5e76\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868", "-10,000.00 -50,000.00 -40,000.00")):
        pages[pg-2] += "\n" + head + "\n\u5355\u4f4d:\u5143"
        pages[pg-1] = "\u9879\u76ee\u8c03\u6574\u524d\u91d1\u989d\u8c03\u6574\u540e\u91d1\u989d\u8c03\u6574\u91d1\u989d\n1." + n.PARENT + " " + amounts
    result = n.paired_interims("1207951249", pages)
    assert all(result["deltas"] + result["adds"])
    assert result["signed"] == [["20190630", n.amount(-3400000)], ["20190930", n.amount(-5000000)]]
    pages[6] = pages[6].replace("-40,000.00", "-40,000.01")
    changed = n.paired_interims("1207951249", pages)
    assert not all(changed["deltas"]) and not all(changed["adds"])
    with pytest.raises(DataQualityError):
        n.same_lines(result, changed)
    pages[5] = pages[5].replace("\u5408\u5e76\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b", "\u6bcd\u516c\u53f8\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b")
    with pytest.raises(DataQualityError):
        n.paired_interims("1207951249", pages)


def test_prefers_2019_consolidated_audit_and_preserves_company_heading():
    pages = [""] * 6
    pages[0] = "\u5927\u534e\u4f1a\u8ba1\u5e08\u4e8b\u52a1\u6240 \u6d59\u6c5f\u4ec1\u667a\u80a1\u4efd\u6709\u9650\u516c\u53f8"
    pages[4] = "2018\u30012019\u5e74\u5ea6\u5408\u5e76\u8d22\u52a1\u62a5\u8868 \u91d1\u989d\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143 \u66f4\u6b63\u524d\u91d1\u989d\u66f4\u6b63\u540e\u91d1\u989d\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u91d1\u989d"
    pages[5] = ("\u5408\u5e76\u5229\u6da6\u8868\n(2018\u5e74\u5ea6)\n\u5f52\u5c5e\u4e8e\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6 91,000.00 18,000.00 -73,000.00\n"
                "\u5408\u5e76\u5229\u6da6\u8868\n(2019\u5e74\u5ea6)\n\u5f52\u5c5e\u4e8e\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6 15,000.00 12,000.00 -3,000.00")
    audited = n.separate_years("1208444767", pages)
    assert audited["signed"] == [["20191231", n.amount(1200000)]]
    pages[5] = pages[5].replace("-3,000.00", "3,000.00")
    with pytest.raises(DataQualityError):
        n.separate_years("1208444767", pages)
    pages[:3] = ["002629 \u6d59\u6c5f\u4ec1\u667a\u80a1\u4efd\u6709\u9650\u516c\u53f8 2019\u5e74\u5ea6\u5408\u5e76\u5229\u6da6\u8868", "\u91d1\u989d\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143 \u5408\u5e76\u5229\u6da6\u8868(2018\u5e74\u5ea6)",
                 "\u516c\u53f8\u5229\u6da6\u8868(2019\u5e74\u5ea6) \u66f4\u6b63\u524d\u91d1\u989d\u66f4\u6b63\u540e\u91d1\u989d \u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u91d1\u989d\n\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\n\u7684\u51c0\u5229\u6da6 15,000.00 12,000.00 -3,000.00"]
    secondary = n.separate_years("1208444764", pages)
    assert secondary["adjusted"] == audited["adjusted"] and not secondary["signed"]


def test_annual_headings_must_match_x_coordinates_not_extraction_order():
    headings = [(230, 130, "\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u91d1\u989d"), (30, 123, "\u66f4\u6b63\u524d\u91d1\u989d"), (130, 123, "\u66f4\u6b63\u540e\u91d1\u989d")]
    assert n.physical(headings, [30, 130, 230], 125) == [30, 130, 230]
    with pytest.raises(DataQualityError):
        n.physical(headings, [30, 230, 130], 125)


def test_contextual_evidence_never_retimes_a_missing_filing_or_fills_an_annual():
    term = dict(role="interim", period="20170331", stamp="20180426", exact=dict(status="missing"), visible=[])
    month = dict(issuer="603042.SH", cutoff="20180427", roles={"interim": term})
    item = dict(code="603042", stamp=term["stamp"], topic="prior_comparison", signed=[[term["period"], "x"]])
    check = compare.notice_for(month, term, {"a": item}, {}, "x", {})
    assert check["category"] == "comparative" and check["same"] and check["other_roles"]
    for updated in (dict(term, stamp=month["cutoff"]), dict(term, stamp="20170426"),
                    dict(term, exact=dict(status="same")), dict(term, period="20170930")):
        with pytest.raises(DataQualityError):
            compare.notice_for(month, updated, {"a": item}, {}, "x", {})


def test_archive_verifies_only_registered_secondary_set_and_is_json_stable(monkeypatch):
    docs = {"path": dict(pages=[3, 5], status="untested")}
    monkeypatch.setitem(run.SPECIAL, "server", n.pin(docs))
    body = run.archived("server", docs)
    assert json.loads(json.dumps(body)) == body and not body["input_changes"] and body["holdout_locked"]
    with pytest.raises(DataQualityError):
        run.archived("server", {})
