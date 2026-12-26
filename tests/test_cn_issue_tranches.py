"""Keep delayed placements, missing currency markers and changed listing dates distinct."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_issue_tranches import compare, placed, unmarked


def test_only_distinct_explicit_tranches_explain_two_dates():
    s = "\u7f51\u4e0b\u914d\u552e\u76842\u4e07\u80a1\u80a1\u7968\u5c06\u4e8e2012\u5e743\u670820\u65e5\u8d77\u4e0a\u5e02\u4ea4\u6613\uff0c\u7f51\u4e0a\u5b9a\u4ef7\u53d1\u884c\u768410\u4e07\u80a1\u80a1\u7968\u5c06\u4e8e2011\u5e7412\u670820\u65e5\u8d77\u4e0a\u5e02\u4ea4\u6613\u3002"
    dates = {"20111220", "20120320"}
    assert placed(s, dates) == dict(online="20111220", offline="20120320", shares=[100000, 20000])
    for changed in [s + s, s.replace("\u7f51\u4e0b\u914d\u552e", "\u7f51\u4e0a\u5b9a\u4ef7\u53d1\u884c"), s.replace("2012\u5e743\u6708", "2011\u5e743\u6708")]:
        with pytest.raises(DataQualityError):
            placed(changed, dates)
    with pytest.raises(DataQualityError):
        placed(s, dates | {"20120120"})


def test_arithmetic_alone_cannot_restore_a_missing_unit():
    s = "\u53d1\u884c\u6570\u91cf:1,000\u80a1\u4e8c\u3001\u53d1\u884c\u4ef7\u683c:1.02/\u80a1\u4e09\u3001\u53d1\u884c\u65b9\u5f0f \u672c\u6b21\u53d1\u884c\u52df\u96c6\u8d44\u91d1\u603b\u989d\u4e3a1,020.00\u5143"
    assert unmarked(s, 102) == dict(missing_currency=True, gross_agrees=True, amount_agrees=True, shares=1000)
    assert not unmarked(s.replace("1,020", "1,010"), 102)["gross_agrees"]
    assert not unmarked(s, 101)["amount_agrees"]
    with pytest.raises(DataQualityError):
        unmarked(s.replace("/\u80a1", "\u5143/\u80a1"), 102)


def test_use_exact_date_and_reference_only():
    day = "20110118"
    fixed = [["002555", day, 102]]
    companies = {"002555": dict(symbol="002555.SZ", state="missing", day=day, direction="above")}
    record = dict(ts_code="002555.SZ", trade_date=day, pre_close=1.02)

    def run(rows):
        return compare(fixed, companies, [day], lambda *_: rows)[0]["state"]

    assert run([record]) == "equal"
    assert run([dict(record, pre_close=None)]) == "absent"
    assert run([dict(record, pre_close=1.03)]) == "different"
    for shifted in ([], [record, record], [dict(record, ts_code="002556.SZ")], [dict(record, trade_date="20110117")]):
        with pytest.raises(DataQualityError):
            run(shifted)
