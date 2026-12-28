import pytest

from deepstock.data.store import DataQualityError

from scripts.cn_monthly_minute_gaps import CLOCK, detail, pin, summary
from scripts.report_cn_monthly_minute_gaps import match


SYMBOL, DAY = "600039.SH", "20120306"


def setup_grid(auction=10):
    values = [(t, {570: auction, 632: 200, 900: 100}.get(t, 0)) for t in CLOCK]
    return detail(SYMBOL, DAY, values), summary(SYMBOL, DAY, values)


@pytest.mark.parametrize("total,expected", [
    (310, []), (311, []), (300, ["auction_subtract", "first_subtract"]), (320, ["auction_add", "first_add"]),
    (210, ["last_subtract"]), (410, ["last_add"]),
])
def test_single_print_tests_are_exact_and_keep_multiple_explanations(total, expected):
    r = match(*setup_grid(), SYMBOL, str(total))
    assert r["matches"] == expected and r["equal"] == (total == 310)
    assert r["category"] == ("exact" if total == 310 else "different")


@pytest.mark.parametrize("total", ["1.2", "NaN", "Infinity", "-1", "0"])
def test_invalid_daily(total):
    with pytest.raises(DataQualityError):
        match(*setup_grid(), SYMBOL, total)


def test_partial_is_not_repaired_even_if_sums_match():
    values = [(t, 200 if t == 632 else 0) for t in CLOCK if t not in (631, 634)]
    result = match(detail(SYMBOL, DAY, values), summary(SYMBOL, DAY, values), SYMBOL, "200")
    assert result["equal"] and result["category"] == "partial" and result["adjacent"]
    assert result["later"] == result["before"] == 1 and not result["matches"]


@pytest.mark.parametrize("key,value", [("omitted", [570]), ("source", "wrong"), ("day", "20120301"),
                                        ("variants", {"first": [], "last": [], "auction": []})])
def test_invalid_receipts(key, value):
    info, source = setup_grid()
    with pytest.raises(DataQualityError):
        match(dict(info, **{key: value}), source, SYMBOL, "300")


def test_missing_stays_separate():
    raw = dict(day=DAY, grid="absent_symbol")
    assert match(dict(day=DAY, source=pin(raw)), raw, SYMBOL, "200") == {"category": "absent"}
