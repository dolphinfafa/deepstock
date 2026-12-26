import numpy as np
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_turnover_windows as w


def test_units_and_independent_integer_intervals():
    bar = dict(vol=12.34, close=10)
    basic = dict(float_share=100, total_share=200, turnover_rate=0.1234, circ_mv=1000, total_mv=2000)
    assert w.compare(bar, basic) == 0
    assert w.compare(bar, {**basic, "turnover_rate": 0.1235}) == w.RATE
    assert w.compare(bar, {**basic, "total_mv": 1999.9999, "circ_mv": 1000.0001}) == w.TOTAL | w.FLOAT
    assert w.compare(bar, {**basic, "total_share": None}) == w.UNKNOWN
    assert w.compare({**bar, "vol": 1.234}, basic) == w.UNKNOWN
    assert w.units("1.00001", 10000) is None


def test_exact_half_step_is_separate():
    bar = dict(vol="0.01", close=1)
    basic = dict(float_share=200, total_share=200, turnover_rate=0, circ_mv=200, total_mv=200)
    assert w.compare(bar, basic) == w.TIE_RATE
    assert w.compare(bar, {**basic, "turnover_rate": 0.0001}) == w.TIE_RATE
    assert w.compare(bar, {**basic, "turnover_rate": 0.0002}) == w.RATE
    assert w.compare({**bar, "close": 0.5}, {**basic, "float_share": 200.0001, "circ_mv": 100,
                                         "total_share": 200.0001, "total_mv": 100}) == w.TIE_FLOAT | w.TIE_TOTAL


def test_windows_include_cutoff_and_never_future_or_stale_day():
    mask = np.zeros((301, 3), dtype=bool)
    mask[[0, 230, 249, 250], [0, 1, 2, 0]] = True
    cuts = np.array([249, 250])
    assert w.counted(mask, cuts, 20).tolist() == [[0, 1, 1], [1, 0, 1]]
    assert w.counted(mask, cuts, 250).tolist() == [[1, 1, 1], [1, 1, 1]]
    for wrong in [[248], [249, 249], [250, 249], [301]]:
        with pytest.raises(DataQualityError):
            w.counted(mask, np.array(wrong), 250)


def test_exchange_day_count_and_other_missing_types():
    states = np.tile(np.arange(8, dtype=np.uint8), (250, 1))
    states[1:, 0] = w.POSITIVE
    flags = np.zeros(states.shape, np.uint16)
    flags[-1, 1] = w.RATE | w.WITHHELD
    cuts = np.array([249])
    counts, checks, masks = w.history(states, flags, cuts, 250)
    assert counts["outside"][0, 0] == 1
    assert masks["complete"].tolist() == [[False, True, True, True, False, False, False, False]]
    assert masks["only_in_history"].sum() == 1
    assert checks["rate"].sum() == checks["withheld"].sum() == 1
    result = w.describe(counts, checks, masks, np.ones((1, 8), dtype=bool))
    assert result["windows"]["zero_only"] == 2
    assert result["windows"]["all_halts"] == 1
    assert result["windows"]["zero_with_quote"] == 1
    assert w.history(states, flags, cuts, 20)[2]["complete"][0, 0]


def test_no_absence_or_quoted_zero_becomes_a_halt():
    def yes(pattern):
        return np.array([v == "1" for v in pattern])

    case = w.classify(yes("01100101"), yes("01110011"), yes("00110010"), yes("00010010"),
                      np.array([0, 3, 3, 2, 2, 3, 3, 2]), yes("01111111"))
    assert case.tolist() == list(range(8))
    with pytest.raises(DataQualityError):
        w.classify(yes("0"), yes("1"), yes("1"), yes("0"), np.array([2]), yes("1"))
    with pytest.raises(DataQualityError):
        w.classify(yes("1"), yes("1"), yes("0"), yes("0"), np.array([0]), yes("1"))


def test_alternate_key_is_flagged_only_on_the_confirmed_continuous_code():
    basis = dict(trade_date="20131114", ts_code="000022.SZ", float_share=100, total_share=200,
                 turnover_rate=0.1234, circ_mv=1000, total_mv=2000)
    bar = dict(trade_date="20131114", ts_code="001872.SZ", vol=12.34, close=10)
    obs = dict(turnover=np.array([0.1234 / 100]), open=np.array([np.nan]))
    data = {"daily": [bar], "daily_basic": [basis]}
    assert w.verify_quotes(data, obs, ["001872.SZ"], "20131114", np.array([True]))[0] == w.BAR_KEY | w.WITHHELD
    with pytest.raises(DataQualityError):
        w.verify_quotes(data, obs, ["000999.SZ"], "20131114", np.array([True]))
    with pytest.raises(DataQualityError):
        w.verify_quotes(data, obs, ["001872.SZ"], "20181226", np.array([True]))
