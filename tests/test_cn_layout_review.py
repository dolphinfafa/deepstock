"""Keep ambiguous labels out. An indirect name match cannot become a new anchor."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_layout_review as rev
from scripts.report_cn_component_coverage import reading
from scripts.report_cn_correction_evidence import amount


def test_full_legal_name_and_year_not_short_name_or_conflicting_heading():
    pg = "\uff38\uff38\u53d1\u5c55\uff08\u96c6\u56e2\uff09\u80a1\u4efd\u6709\u9650\u516c\u53f8\n\u4e8c\u039f\u4e00\u4e00\u5e74\u534a\u5e74\u5ea6\u62a5\u544a"
    assert rev.legal_name(pg) == "XX\u53d1\u5c55(\u96c6\u56e2)\u80a1\u4efd\u6709\u9650\u516c\u53f8"
    assert rev.caption([pg], "20110630") == "exact"
    assert rev.caption([pg + "\n2010\u5e74\u534a\u5e74\u5ea6\u62a5\u544a"], "20110630") == "multiple"
    assert rev.caption(["2018\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a"], "20170331") == "other"
    assert rev.caption(["\u8bc1\u5238\u4ee3\u7801 002221\n2010\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a"], "20100930") == "exact"
    assert rev.caption(["2011\u5e744\u67081\u65e5"], "20101231") == "absent"
    assert rev.legal_name(pg + "\n\u53e6\u4e00\u5bb6\u80a1\u4efd\u6709\u9650\u516c\u53f8") is None
    assert rev.legal_name("\u5173\u4e8e\u7532\u4e59\u516c\u53f8\u80a1\u4efd\u6709\u9650\u516c\u53f8\u7684\u8bf4\u660e") is None


def test_do_not_recognize_arbitrary_six_digit_numbers():
    code = "002111"
    assert rev.identity(["\u90ae\u653f\u7f16\u7801:002111"], code) == "absent"
    assert rev.identity(["\u6df1\u5733\u8bc1\u5238\u4ea4\u6613\u6240 \u5730\u5740 \u90ae\u7f16002111"], code) == "absent"
    assert rev.identity(["\u80a1\u7968\u4ee3\u7801\uff1a002111"], code) == "label"
    assert rev.identity(["002111\n2013\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a"], code) == "cover"
    assert rev.identity(["A\u80a1 \u7532\u4e59 002111 \u6df1\u5733\u8bc1\u5238\u4ea4\u6613\u6240"], code) == "market_row"
    assert rev.identity(["\u80a1\u7968\u4ee3\u7801\uff1a002111\n\u8bc1\u5238\u4ee3\u7801\uff1a002112"], code) == "other_code"
    assert rev.identity(["\u8bc1\u5238\u4ee3\u7801\uff1a0021111"], code) == "absent"


def anchor(day, period="20111231", identifier="label"):
    return dict(day=day, period=period, identifier=identifier, status="unmarked", caption="exact",
                company="issuer", code="002111", organization="abc")


def test_only_a_separate_code_can_anchor_an_exact_name():
    docs = {"target": anchor("20120430", "20120331", "absent"),
            "similar": anchor("20120327", "20120331"), "unnamed": anchor("20120422", identifier="absent")}
    assert rev.match("target", "20120701", docs, rev.names_index(docs)) == ("unresolved", None)
    for day, state in [("20120401", "earlier"), ("20120430", "same_day"),
                       ("20120502", "subsequent"), ("20120701", "after_cutoff")]:
        docs["proof"] = anchor(day)
        assert rev.match("target", "20120701", docs, rev.names_index(docs))[0] == state
    docs["proof"] = anchor("20120401")
    for key, value in [("status", "cancelled"), ("caption", "absent"), ("company", "other"),
                       ("organization", "other"), ("code", "002112")]:
        updated = dict(docs, proof=dict(docs["proof"], **{key: value}))
        assert rev.match("target", "20120701", updated, rev.names_index(updated)) == ("unresolved", None)
    docs["other"] = dict(docs["proof"], code="002112")
    assert rev.match("target", "20120701", docs, rev.names_index(docs)) == ("unresolved", None)
    with pytest.raises(DataQualityError):
        rev.match("target", "20120430", docs, rev.names_index(docs))


def test_reject_partial_period_proforma_and_scaled_narratives_even_with_matching_digits():
    for banner, row, period in [
        ("2018\u5e742017\u5e74 \u5355\u4f4d:\u5143 \u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6307\u6807 \u7b2c\u4e00\u5b63\u5ea6\u7b2c\u4e8c\u5b63\u5ea6\u7b2c\u4e09\u5b63\u5ea6\u7b2c\u56db\u5b63\u5ea6",
         "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6 1,234.56 2,345.67 3,456.78 4,567.89", "20181231"),
        ("\u6a21\u62df1-9\u6708\u5408\u5e76\u5229\u6da6\u8868 \u5355\u4f4d:\u5143 \u672c\u671f\u53d1\u751f\u989d \u4e0a\u671f\u53d1\u751f\u989d",
         "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6 1,234.56 2,345.67", "20200930"),
        ("\u5355\u4f4d:\u5143 \u672c\u62a5\u544a\u671f \u4e0a\u5e74\u540c\u671f", "\u5b9e\u73b0\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da61,234.56\u4e07\u5143,\u8f83\u4e0a\u5e74\u540c\u671f\u589e\u52a02,345.67\u4e07\u5143", "20180331"),
        ("\u5355\u4f4d:\u5143 \u672c\u62a5\u544a\u671f \u4e0a\u5e74\u540c\u671f", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6 \u02c91,234.56 2,345.67", "20180331"),
    ]:
        pages = [banner + "\n" + row]
        key = amount(123456)
        old = reading(pages, period, {key})
        new = reading(pages, period, {key}, secondary=True)
        assert "excluded" not in old and old["locations"]
        assert not new["locations"] and new["excluded"]


def test_normalize_fullwidth_before_looking_for_decimal_point():
    p = ["\u5355\u4f4d:\u5143 \u672c\u62a5\u544a\u671f \u4e0a\u5e74\u540c\u671f\n\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6 \uff11\uff0c\uff12\uff13\uff14\uff0e\uff15\uff16 \uff12\uff0c\uff13\uff14\uff15\uff0e\uff16\uff17"]
    hit = amount(123456)
    assert reading(p, "20180630", {hit})["locations"] == []
    assert reading(p, "20180630", {hit}, secondary=True)["locations"][0][5] == hit

def test_organization_must_come_from_the_full_receipt(monkeypatch):
    args = {"stock": "002111,org"}
    expected = rev.pin({rev.pin(args): "digest"})
    monkeypatch.setattr(rev, "PAGES", expected)
    records = {("002111", "period", "forms"): {1: (args, "org", None, "digest")}}
    assert rev.organizations(records) == {"002111": "org"}
    records[("002111", "other", "forms")] = {1: ({"stock": "002111,other"}, "other", None, "digest")}
    with pytest.raises(DataQualityError):
        rev.organizations(records)
    with pytest.raises(DataQualityError):
        rev.organizations({})
