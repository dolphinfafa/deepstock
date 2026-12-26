"""A selected term requires a real signed token on the correct date."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_native_amounts as raw


def test_signs_and_page_evidence_are_exact():
    target = raw.amount(123456)
    rejected = ["(1,234.56)", "1,234.567", "\u22121,234.56", "1,234.56 %", "- 1,234.56", "-\n1,234.56"]
    assert raw.signed_pages(rejected, target) == (None, [])
    assert raw.signed_pages(["-\n", "1,234.56"], target) == (None, [])
    assert raw.signed_pages(["\u51c0\u5229\u6da6 \u22121,234.56", "", "-1234.56"], raw.amount(-123456)) == (
        -123456, [[1, [1]], [3, [1]]])
    assert raw.signed_pages(["1,234.56\n1,234.56"], target) == (123456, [[1, [1, 2]]])


def test_fiscal_period_and_code_are_checked_independently():
    p = ["\u516c\u53f8 \u4e8c\u3007\u4e00\u516b\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a \u8bc1\u5238\u4ee3\u7801\uff1a000001"]
    assert raw.markers(p, "000001", "20180930") == dict(printed=True, caption=True)
    assert not raw.markers(p, "000001", "20180630")["caption"]
    assert not raw.markers(["\u5e74\u5ea6 1000001"], "000001", "20181231")["printed"]
    assert raw.markers(["2018\u5e74\u5e74\u5ea6\u62a5\u544a"], "000001", "20181231")["caption"]
    assert raw.markers(["2018\u5e74\u5ea6\u62a5\u544a"], "000001", "20181231")["caption"]
    assert not raw.markers(["2018\u5e74\u7b2c1\u5b63\u5ea6\u62a5\u544a"], "000001", "20181231")["caption"]


def test_signed_replay_does_not_reuse_primary_amounts():
    item = dict(c="000001.SZ", cut="20181031", cohort="strict", complete=True, issues=[],
                parts={}, signed=raw.amount(-30000))
    readings, amounts = {}, {}
    data = [("current", "20180930", "20181025", -90000), ("annual", "20171231", "20180325", 50000),
            ("interim", "20170930", "20171025", -10000)]
    for role, period, d, value in data:
        path = "finalpage/" + d[:4] + "-" + d[4:6] + "-" + d[6:] + "/1.PDF"
        item["parts"][role] = dict(evidence="two_columns", token=raw.amount(value), period=period,
                                   issues=[], stamp=d, releases=[[d, "unmarked", "two_columns", path]])
        readings[path] = dict(printed=True, caption=True, code="000001", found=[[1, [1]], [4, [2]]],
                              corroborated=[1, 4], token=raw.amount(value), period=period)
        amounts[path] = value
    assert raw.rebuild(item, readings, amounts)["verified"]
    with pytest.raises(DataQualityError):
        raw.rebuild(dict(item, signed=raw.amount(30000)), readings, amounts)
    with pytest.raises(DataQualityError):
        raw.rebuild(dict(item, cut="20181025"), readings, amounts)
    other = deepcopy(readings)
    other[path]["printed"] = False
    assert raw.rebuild(item, other, amounts)["problems"] == ["no_printed_code"]
    other[path]["corroborated"] = [2]
    assert not raw.rebuild(item, other, amounts)["verified"]
    amounts[path] = None
    assert not raw.rebuild(item, readings, amounts)["arithmetic"]
