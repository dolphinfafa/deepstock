import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_monthly_closing_minutes as src
from scripts import report_cn_monthly_verified_auction as review


DAY, SYMBOL = src.ENTRIES[0]


def inputs(late=False):
    base = {t: 0 for t in src.CLOCK}
    base.update({570: 5, 575: 3, 896: 100, 897: 200, 898: 50 if late else 0, 900: 600})
    day = dict(src.closing(SYMBOL, DAY, list(base.items())), symbol=SYMBOL)
    bars = {k: (1, 0) for k in src.STAMPS}
    bars["0935"] = (1, 8)
    bars["1500"] = (1, sum(base.values())-8)
    evidence = dict(day=DAY, code=SYMBOL, secondary_same=True, primary_same=True,
                    primary=dict(total=dict(both=False), remainder=dict(both=True)),
                    secondary=dict(total=dict(both=False), remainder=dict(both=True)))
    return day, bars, sum(base.values()), sum(base.values()), 600, evidence


@pytest.mark.parametrize("late", [False, True])
def test_intermediate_label_preserved(late):
    r = review.measures(*inputs(late))
    assert r["all_five"] and r["final"] and not r["from_1457"]
    assert r["after_1457"] == (not late) and r["matching_five"] == 48
    assert not r["first_without_open"] and r["same_first"]
    assert r["secondary"][2]["both"] == (None if late else True)
    assert r["secondary"][3]["both"] and r["secondary"][4]["match"] == "remainder"
    assert r["secondary"][5]["both"] is False


def test_monitor_mismatch_in_individual_blocks_even_on_equal_day():
    value, bars, *args = inputs()
    bars["0935"], bars["0940"] = (1, 3), (1, 5)
    r = review.measures(value, bars, *args)
    assert r["differences"] == ["0935", "0940"] and r["first_without_open"]
    assert r["by_secondary"] and not r["all_five"]


def test_different_daily_quantities_do_not_share_a_test():
    value, bars, a, b, call, before = inputs()
    out = review.measures(value, bars, a-34, b, call, dict(before, primary_same=False))
    assert not out["by_primary"] and out["by_secondary"]
    assert out["primary"][2]["both"] is None and out["secondary"][2]["both"]


@pytest.mark.parametrize("which", ["grid", "tail", "side", "activity", "total", "missing", "small"])
def test_clock_or_volume_disagreement_stops(which):
    row, bars, a, b, call, old = inputs()
    if which == "grid":
        row["grid"] = "partial"
    if which == "tail":
        row["suffix"][-1] = "corrupt"
    if which == "side":
        old["day"] = "20220101"
    if which == "activity":
        row["positive"].append(899)
    if which == "total":
        row["total"] = "other"
    if which == "missing":
        bars.pop("1455")
    if which == "small":
        call = 0
    with pytest.raises(DataQualityError):
        review.measures(row, bars, a, b, call, old)
