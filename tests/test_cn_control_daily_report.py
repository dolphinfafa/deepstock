"""Preserve both rates, price, quantity and nontrading gaps independently."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_control_daily import LABELS, POSITIVE, assess, intervals, totals


def sample(other=("2.0000", "100", "1.000000"), retained=None):
    t = dict(day="x", observed="test", status=LABELS[POSITIVE], row=["x", 10000, 20000, "valid"])
    bar = dict(trade_date="x", ts_code="a", vol="1", close="2")
    basic = dict(bar, turnover_rate="1.0000", total_share="2", float_share="1")
    return assess([t], 0, "a", bar, basic, other, retained)


@pytest.mark.parametrize("rate,flag", [("0.999950", False), ("1.000050", False), ("0.999949", True),
                                       ("1.000051", True), ("0.000000", True)])
def test_six_place_comparison_keeps_endpoints(rate, flag):
    r = sample(("2.0000", "100", rate))
    assert r["different"] == flag and r["quantity"] and r["close"]
    assert r["zero"] == (rate == "0.000000")
    assert r["readings"]["current"]["first"] == "in"


def test_preserve_disagreement_and_prior_receipt():
    r = sample(("2.0100", "200", "2.000000"))
    assert r["different"] and not r["close"] and not r["quantity"]
    assert r["readings"]["current"]["second"] == "in"
    with pytest.raises(DataQualityError):
        sample(("2", "100", "1.0000"))
    with pytest.raises(DataQualityError):
        sample(retained=dict(dispute=True, readings={}))
    assert sample(retained=dict(dispute=False, readings=sample()["readings"]))["held"]


def test_missing_and_precision_break_runs():
    a = sample()
    rows = [dict(a, day="1"), dict(a, day="2", held=True), dict(day="3", status="halt"),
            dict(a, day="4"), dict(sample(("2", "100", "0.500000")), day="5")]
    groups = intervals(rows)
    assert [r["dates"] for r in groups] == [2, 1, 1, 1]
    assert groups[0]["retained"] == 1 and groups[-1]["state"] == ["different", "total"]
    count = totals(rows)
    assert count["observed"] == 4 and count["different"] == 1 and count["same"] == 3
