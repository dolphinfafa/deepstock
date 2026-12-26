"""Check parent earnings duration, units, signs, date and publication role."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_issue_exceptions import compare_printed, previous, verify_notice


def test_rounded_ten_thousand_cannot_disambiguate():
    readings = {"0": -1234450.01, "1": -1234549.99}
    assert compare_printed(readings, -12345, scaled=True) == ["0", "1"]
    assert compare_printed(readings, 12345, scaled=True) == []
    assert compare_printed(readings, -123445001, scaled=False) == ["0"]
    assert compare_printed(readings, -12345, scaled=False) == []


def test_distinguish_prior_and_quarterly_and_parent():
    lines = ["\u5355\u4f4d:\u5143"] + [""] * 31
    lines[15] = "\u9879\u76ee   2011 \u5e74 1-9 \u6708    2010 \u5e74 1-9 \u6708"
    lines[18] = "\u5f52\u5c5e\u4e8e\u53d1\u884c\u4eba\u80a1\u4e1c\u7684\u51c0\u5229\u6da6  3,333.00  -4,444.00  8.1%"
    lines[27] = lines[15].replace("1-9", "7-9")
    lines[30] = lines[18].replace("-4,444", "2,222")
    page = "\n".join(lines)
    assert previous(page, "002640") == -444400
    assert previous(page, "002640", quarter=True) == 222200
    for bad in (page.replace("1-9", "7-9"), page.replace("\u5355\u4f4d:\u5143", "\u5355\u4f4d:\u4e07\u5143"),
                page.replace("\u5f52\u5c5e\u4e8e", "\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca\u540e\u5f52\u5c5e\u4e8e"), page.replace("8.1%", "6,100.00")):
        with pytest.raises(DataQualityError):
            previous(bad, "002640")


def test_both_dates_and_right_issuer_are_required():
    row = dict(code="600656", day="20160512", digest="abc",
               pages=["\u622a\u6b62 2016 \u5e745\u670811\u65e5\uff0c\u9000\u5e02\u6574\u7406\u671f\u5df2\u7ed3\u675f\u30022016\u5e745\u670813\u65e5\u88ab\u4e0a\u6d77\u8bc1\u5238\u4ea4\u6613\u6240\u4e88\u4ee5\u6458\u724c\u3002"])
    assert verify_notice("1202317888", row)["role"] == "ended"
    for changed in [dict(row, code="600610"), dict(row, pages=[row["pages"][0].replace("11\u65e5", "12\u65e5")])]:
        with pytest.raises(DataQualityError):
            verify_notice("1202317888", changed)
