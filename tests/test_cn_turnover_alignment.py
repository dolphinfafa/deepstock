"""Calendar displacement and rate tests use identical inputs across all neighboring sessions."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_turnover_alignment as review

DAY = "20180228"
CODE = "600001.SH"
ROW = [DAY, "control", CODE, "peer", 0, 1234, 1000000, 2000000, 1000, 1234, 10000000, 20000000]
CONTROL = dict(day=DAY, code=CODE, group="peer", within_fen=True, rate=True, free_rate=True, daily_market=True,
               factor_ten=False)
ITEM = dict(close=10, free_share=50, turnover_rate_f=0.2468)


def test_close_alone_is_not_a_shift_and_duplicate_complete_is_a_tie():
    prices = {-1: [1000, 1233], 0: [1000, 1234], 1: [1001, 1234]}
    one = review.alignment(ROW, ITEM, CONTROL, prices)
    assert one["status"] == "same" and one["match"]["complete"] == [0]
    assert one["match"]["close"] == [-1, 0] and one["match"]["both"] == [0, 1]
    two = review.alignment(ROW, ITEM, CONTROL, {**prices, 2: prices[0]})
    assert two["status"] == "tie" and two["missing"] == [-2]
    assert review.alternatives([one, two], "complete") == dict(any=2, same=2, earlier=0, later=1, ties=1, away_only=0)


def test_unique_shift_requires_both_denominators_and_the_same_price():
    row = list(ROW)
    row[5] -= 10
    quotes = {0: [1000, row[5]], 1: [1000, 1234]}
    initial = dict(CONTROL, rate=False, free_rate=False)
    result = review.alignment(row, ITEM, initial, quotes)
    assert result["match"]["complete"] == [1] and result["status"] == "shift"
    assert not review.disputed(result) and review.disputed(dict(result, group="case"))
    assert review.alignment(row, dict(ITEM, turnover_rate_f=0.4), initial, quotes)["status"] == "none"
    with pytest.raises(DataQualityError):
        review.alignment(row, ITEM, CONTROL, quotes)
    with pytest.raises(DataQualityError):
        review.alignment(row, ITEM, initial, dict(quotes, x=[0, 1234]))


def test_original_exchange_identity_and_listing_boundaries():
    key = ("20131112", "001872.SZ", "000022.SZ")
    _, master, code = key
    assert review.identify(code, 4, {master}, {master: (0, 5)}) == master
    with pytest.raises(DataQualityError):
        review.identify(code, 5, {master}, {master: (0, 5)})
    with pytest.raises(DataQualityError):
        review.identify(code, 4, {code, master}, {code: (0, 9), master: (0, 5)})
    seen = {}
    assert review.coalesce([[1, 2], [1, 2]], key, seen) == [1, 2] and seen == {key: review.pin([1, 2])}
    for values, identity in (([[1, 2], [1, 3]], key), ([[1, 2]] * 3, key), ([[1, 2]] * 2, (DAY, master, code))):
        with pytest.raises(DataQualityError):
            review.coalesce(values, identity, {})
    assert review.coalesce([], key, {}) is None


def test_expiry_is_first_excluded_exchange_close():
    days = ["20180223", "20180226", "20180227", DAY]
    pos = {d: i for i, d in enumerate(days)}

    def seen(at, until):
        return review.appearances(days[at], CODE, "other", 2, days[until], CODE, days, pos)

    assert seen(0, 0)["remaining"] == 2 and seen(0, 1)["remaining"] == 1
    assert seen(0, 1)["expires"] == days[2] and seen(0, 2) is None
    assert seen(2, 1) is None and seen(2, 3)["expires"] is None
    assert review.appearances(days[0], CODE, "other", 2, days[1], "600002.SH", days, pos) is None
