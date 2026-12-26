"""Trading evidence is separate from execution and the source of the original flags."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_daily_conflicts as check


def example(day="2010-02-23", quantity="320"):
    return [day, *(["ignored"] * 6), quantity, "ignored", "ignored"]


def test_label_requires_unit_and_identity():
    pytest.importorskip("lxml.html")
    text = "<title>Company (600898)</title><table><tr>" + "".join(
        f"<th>{k}</th>" for k in ("\u65e5\u671f", "\u5f00\u76d8", "\u6536\u76d8", "\u6da8\u8dcc\u989d", "\u6da8\u8dcc\u5e45", "\u6700\u4f4e", "\u6700\u9ad8", "\u6210\u4ea4\u91cf(\u624b)")) + "</tr></table>"
    check.headings(text, "600898")
    for bad in (text.replace("\u624b", "\u80a1"), text.replace("600898", "000898")):
        with pytest.raises(DataQualityError):
            check.headings(bad, "600898")


def test_unadjusted_daily_volume_ignores_every_other_field():
    payload = dict(code="cn_600898", hq=[example()], status=0)
    days = ["20100223", "20100224"]
    assert check.volume_only([payload], "600898", days) == {"20100223": 320}
    for bad in [dict(code="other"), dict(status=1), dict(hq=[example(), example()]),
                dict(hq=[example("2010-02-24"), example()]), dict(hq=[example("2010-02-25")]),
                dict(hq=[example(quantity="320.5")]), dict(hq=[example(quantity="0")])]:
        with pytest.raises(DataQualityError):
            check.volume_only([payload | bad], "600898", days)


def test_mismatches_never_turn_absence_into_zero_or_rounded_equality_into_exact():
    assert check.compare(None, None) == "both_absent"
    assert check.compare(None, 301) == "primary_missing"
    assert check.compare(300, None) == "additional_missing"
    assert check.compare(300.0, 300) == "exact"
    assert check.compare(300.50, 301) == "same_rounded_lots"
    assert check.compare(300.50, 300) == "different"
    with pytest.raises(DataQualityError):
        check.compare(0, 1)
