import pytest

from deepstock.data.store import DataQualityError


from scripts import report_cn_monthly_source_intersections as register


KEY = ("600345.SH", "20120229")


def sample(offset, age="mature"):
    return dict(offset=offset, symbol=KEY[0], issuer=KEY[0], day=KEY[1] if not offset else "2012030"+str(offset),
                cutoff=KEY[1], age=age, grid="different", timing="later", known="0930_to_1030", verified=False,
                issuer_hour=False, literal=False, band=False, second_timing="unavailable", daily_equal=True)


def test_keep_different_monthly_slots():
    rows = list(map(sample, [0, 1, 2]))
    output = register.joins(rows, {KEY: (True, True)}, {KEY: (["cut_dispute"], ["later_dispute"])}, {})
    record, = output
    assert [r["offset"] for r in record["cutoff_dates"]] == [0]
    assert [r["offset"] for r in record["subsequent"]] == [1, 2]
    counts = register.profile(output)
    assert counts["dates"] == 3 and counts["months"] == counts["both"] == counts["repeated"] == 1


@pytest.mark.parametrize("offsets", [[1, 1], [2, 1], [6], [0, 1]])
def test_reject_repeats_order_and_unmatched_flags(offsets):
    with pytest.raises(DataQualityError):
        register.joins(list(map(sample, offsets)), {KEY: (False, True)}, {KEY: ([], ["later_dispute"])}, {})


def test_new_listing_and_missing_mature():
    row, = register.joins([sample(1, "future_listing")], {}, {}, {})
    assert row["group"] == "future_listing" and not row["flagged"]
    with pytest.raises(DataQualityError):
        register.joins([sample(1)], {}, {}, {})
    with pytest.raises(DataQualityError):
        register.joins([], {KEY: (True, True)}, {KEY: ([], ["later_dispute"])}, {})


def test_rolling_window_boundaries():
    case = dict(side="case", symbol=KEY[0], day=KEY[1], uses=3, first=898, skipped=[], active_1458=True)
    positions = {"a": -1, KEY[1]: 0, "b": 19, "c": 20, "d": 250}
    keys = {(KEY[0], cut): (True, False) for cut in positions}
    review = {k: dict(group="market", days=[dict(day=KEY[1], historical=k[0], age=positions[k[1]])]) for k in keys}
    rows = register.closing([case], {KEY[0]: list(positions)}, keys, positions, review)
    result = register.uses(rows)
    assert result["uses"] == 3 and result["short"] == 2 and result["cutoff"] == 1
    with pytest.raises(DataQualityError):
        register.closing([case], {KEY[0]: list(positions)}, keys, positions, {})
