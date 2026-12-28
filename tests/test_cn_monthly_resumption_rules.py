import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_monthly_resumption_rules as study


def test_later_abbreviation_terms_are_separate():
    text = "000672\u516c\u53f8\u8bc1\u5238\u7b80\u79f0\u81ea2013\u5e744\u670826\u65e5\u8d77\u53d1\u751f\u53d8\u66f4\u4e3a\u4e0a\u5cf0\u6c34\u6ce5\u3002\u9996\u65e5\u4e0d\u8bbe\u6da8\u8dcc\u5e45\u9650\u5236,\u4e0b\u4e00\u4e2a\u4ea4\u6613\u65e5\u8d77,\u6da8\u8dcc\u5e45\u9650\u5236\u4e3a10%\u3002"
    assert study.wording("000672.SZ", "20130426", text, True)["next_percent"] == 10
    assert study.wording("000672.SZ", "20130426", text.replace("10%", "5%"))["next_percent"] == 5
    for bad in [text, text.replace("000672", "000688"), text.replace("26\u65e5", "27\u65e5")]:
        with pytest.raises(DataQualityError):
            study.wording("000672.SZ", "20130426", bad)


def test_no_band_is_not_evidence_of_no_halt():
    text = "600385\u4e0d\u8bbe\u6da8\u8dcc\u5e45\u9650\u5236\u3002\u65b0\u80a1\u4e0a\u5e02\u9996\u65e5\u76d8\u4e2d\u4e34\u65f6\u505c\u724c\u3002\u8865\u5145\u66f4\u6b63\u540e\u7684\u5185\u5bb9:\u4e0d\u8bbe\u6da8\u8dcc\u5e45\u9650\u5236\u3002\u8bc1\u5238\u5f02\u5e38\u4ea4\u6613\u5b9e\u65f6\u76d1\u63a7\u7ec6\u5219"
    assert study.wording("600385.SH", "20140806", text, True)["terms"] == "corrected_halt"
    for term in ["\u65b0\u80a1\u4e0a\u5e02\u9996\u65e5\u76d8\u4e2d\u4e34\u65f6\u505c\u724c", "\u8bc1\u5238\u5f02\u5e38\u4ea4\u6613\u5b9e\u65f6\u76d1\u63a7\u7ec6\u5219", "\u8865\u5145\u66f4\u6b63\u540e\u7684\u5185\u5bb9:", "\u4e0d\u8bbe\u6da8\u8dcc\u5e45\u9650\u5236"]:
        with pytest.raises(DataQualityError):
            study.wording("600385.SH", "20140806", text.replace(term, ""), True)


def test_return_of_different_share_classes():
    text = "600751,2013\u5e746\u67084\u65e5\u516c\u53f8A\u80a1\u80a1\u7968\u590d\u724c,\u5f53\u65e5\u516c\u53f8A\u80a1\u80a1\u7968\u4e0d\u8bbe\u6da8\u8dcc\u5e45\u9650\u5236\u3002B\u80a1\u80a1\u4e1c\u8f6c\u589e\u80a1\u4efd\u4e0a\u5e02\u4ea4\u6613\u65e5\u4e3a2013\u5e746\u67087\u65e5"
    result = study.wording("600751.SH", "20130604", text)
    assert result["terms"] == "separate_classes" and result["next_percent"] is None
    for value in [text.replace("7\u65e5", "4\u65e5"), text.replace("A\u80a1", "B\u80a1"), text.replace("6\u67084\u65e5", "6\u67087\u65e5")]:
        with pytest.raises(DataQualityError):
            study.wording("600751.SH", "20130604", value)


def test_reader_disagreement(monkeypatch):
    item = "000688\u9996\u4e2a\u4ea4\u6613\u65e5\u4e3a2013\u5e744\u670826\u65e5,\u6062\u590d\u4e0a\u5e02\u9996\u65e5\u4e0d\u8bbe\u6da8\u8dcc\u5e45\u9650\u5236,\u4e0b\u4e00\u4e2a\u4ea4\u6613\u65e5\u8d77\u6da8\u8dcc\u5e45\u9650\u5236\u4e3a10%"
    fake = {"pypdf": [item], "pdfium": [item.replace("10%", "5%")]}
    monkeypatch.setattr(study, "available", lambda *a: (fake, dict(complete=True, pages=1, texts="s")))
    with pytest.raises(DataQualityError):
        study.check(None, "hash", None, "000688.SZ", "20130426", 1, None)
