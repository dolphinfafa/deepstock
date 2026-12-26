"""Prior amounts must be explicit. Compare signs, printed roles, calendars, disagreements and reader failures."""
from copy import deepcopy
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_prior_fields as fields
from scripts.report_cn_prior_readings import expanded

FIRM = "\u6d4b\u8bd5\u79d1\u6280\u80a1\u4efd\u6709\u9650\u516c\u53f8"
CODE = "000001"
PERIOD = "20190331"
TITLE = FIRM + "2019\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\n\u8bc1\u5238\u4ee3\u7801:000001\n\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e\n\u5355\u4f4d:\u5143"
PRIOR = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6(\u5143)"
ORIGINAL = fields.amount(-3200000)
LATER = fields.amount(2500000)
NOW = fields.amount(1200000)


def summary(head, line, label=PRIOR):
    return "\n".join([TITLE, head, "\u8425\u4e1a\u6536\u5165(\u5143) 50,000.00 32,000.00 56.25%", label + " " + line])


def record(left, right=None, errors=None):
    return fields.document(dict(source="raw", issues=errors or {"pdfium": [], "pypdf": []},
                                pages={"pdfium": [left], "pypdf": [right or left]}), CODE, PERIOD, "receipt")


def test_current_and_cumulative_are_not_the_prior_even_when_head_says_growth():
    doc = summary("\u62a5\u544a\u671f \u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b \u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)", "12,000.00 12,000.00 17.9%")
    got = record(doc)
    assert got["status"] == "direct"
    assert got["common"] == [[1, "cumulative_only", NOW, None, None]]
    separate = summary("\u672c\u62a5\u544a\u671f \u4e0a\u5e74\u540c\u671f \u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)", "12,000.00 -32,000.00 17.9%")
    assert record(separate)["common"] == [[1, "summary_pair", NOW, ORIGINAL, None]]


@pytest.mark.parametrize("head,amounts,kind", [
    ("\u8c03\u6574\u524d \u8c03\u6574\u540e \u8c03\u6574\u540e", "-32,000.00 25,000.00", "before_first"),
    ("\u8c03\u6574\u540e \u8c03\u6574\u524d \u8c03\u6574\u540e", "25,000.00 -32,000.00", "after_first"),
    ("\u66f4\u6b63\u524d \u66f4\u6b63\u540e", "-32,000.00 25,000.00", "before_first"),
])
def test_before_and_after_require_printed_order(head, amounts, kind):
    data = summary("\u672c\u62a5\u544a\u671f \u4e0a\u5e74\u540c\u671f \u540c\u6bd4\u589e\u51cf(%)\n" + head, "12,000.00 " + amounts + " 120.00%")
    assert record(data)["common"] == [[1, "explicit_" + kind, NOW, LATER, ORIGINAL]]


def test_ordinary_and_adjusted_terms_cannot_be_recognized_by_value_alone():
    assert not record(summary("\u672c\u62a5\u544a\u671f \u4e0a\u5e74\u540c\u671f", "12,000.00 -32,000.00 25,000.00"))["common"]
    assert not record(summary("\u672c\u62a5\u544a\u671f \u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf", "12,000.00 -32,000.00"))["common"]
    assert not record(summary("\u672c\u62a5\u544a\u671f \u4e0a\u5e74\u540c\u671f \u5355\u4f4d:\u4e07\u5143", "12,000.00 -32,000.00"))["common"]
    assert not record(summary("\u672c\u62a5\u544a\u671f \u4e0a\u5e74\u540c\u671f", "12,000.00 -32,000.00", "\u51c0\u5229\u6da6"))["common"]
    assert not record(summary("\u672c\u62a5\u544a\u671f \u4e0a\u5e74\u540c\u671f", "12,000.00 -32,000.00", "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u975e\u51c0\u5229\u6da6"))["common"]
    for value in ("- 12,000.00", "(12,000.00)", "+12,000.00", "3, 000,000.00", "12,000.00 %", "12,000.001"):
        assert not fields.amounts(value)


def test_nine_months_require_the_cumulative_header_and_correct_period():
    row = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6 12,000.00 25,000.00"
    def check(header):
        return fields.parse(["\u5408\u5e76\u5229\u6da6\u8868\n\u5355\u4f4d:\u5143\n" + header + "\n" + row], CODE, "20190930")["cells"]
    assert not check("\u672c\u671f \u4e0a\u671f 2019\u5e747-9\u6708")
    assert check("\u672c\u671f \u4e0a\u671f 2019\u5e741-9\u6708 2018\u5e741-9\u6708") == [[1, 4, "statement_pair", NOW, LATER, None]]


def test_competing_comparisons_and_information_in_only_one_reader_are_kept():
    first = summary("\u672c\u62a5\u544a\u671f \u4e0a\u5e74\u540c\u671f", "12,000.00 25,000.00")
    second = summary("\u672c\u62a5\u544a\u671f \u4e0a\u5e74\u540c\u671f", "12,000.00 -32,000.00")
    got = record(first, second)
    assert got["conflict"] == [False, True, False] and not got["common"]
    single = record(first, "no text")
    assert single["pdfium"]["cells"] and not single["common"]
    assert record(first, first.replace("000001", "000002"))["status"] == "conflict"
    assert record(first, first.replace("2019", "2017"))["status"] == "conflict"


def test_legacy_result_must_retain_the_entire_first_reader():
    text = summary("\u672c\u62a5\u544a\u671f \u4e0a\u5e74\u540c\u671f", "12,000.00 -32,000.00")
    old = record(text, "unreadable", errors={"pdfium": [], "pypdf": [[1, "DeprecationError"]]})
    new = record(text)
    packet = dict(records={"a": old}, secondary={"a": dict(outcome="expanded", reading=deepcopy(new))})
    assert expanded(packet)["a"] == new and packet["records"]["a"] == old
    packet["secondary"]["a"]["reading"]["source"] = "another"
    with pytest.raises(DataQualityError):
        expanded(packet)
