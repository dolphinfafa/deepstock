"""Keep exact shares, whole lots and alternate turnover precision distinct."""
import pytest

from deepstock.data.store import DataQualityError


from scripts.report_cn_monthly_volume_unit import cross_section, sizes, summary, variants, venue_check


@pytest.mark.parametrize("qty,expected", [(1, 0), (49, 0), (50, 100), (51, 100), (100, 100), (250, 300)])
def test_nearest_hundred(qty, expected):
    result = sizes(qty)
    assert result["original"] == qty
    assert result["lower"] <= qty <= result["upper"]
    assert result["upper"] - result["lower"] == (100 if qty % 100 else 0)
    assert result["nearest"] == expected


@pytest.mark.parametrize("invalid", [0, -10, 1.5, True, None])
def test_invalid_counts(invalid):
    with pytest.raises(DataQualityError):
        sizes(invalid)


def test_joint_rounding_changes_one_rate_and_disagrees_with_the_other_source():
    row = variants(149, 1000000, 100, 500000, 200, 14900)
    assert row["distance"] == "half_lot" and row["endpoint"] == "down"
    assert not row["tests"]["original"]["both"] and row["tests"]["original"]["second"]
    assert row["tests"]["nearest"]["both"] and not row["tests"]["nearest"]["second"]
    opposite = variants(151, 1000000, 151, 500000, 302, 15100)
    counts = summary([dict(first=r) for r in (row, opposite)], "first")
    assert counts["lost"] == counts["gained"] == 1


def test_joint_interval_can_be_empty():
    assert variants(250, 1000000, 250, 1000000, 300, 25000)["distance"] == "disjoint"


DAY = "20141225"
CASE = dict(ts_code="002241.SZ", trade_date=DAY, float_share=100, vol="1.49", turnover_rate="0.0100")
OLD = dict(CASE, ts_code="000022.SZ", turnover_rate="0.0149")
NEW = dict(OLD, ts_code="001872.SZ")


def test_identical_alias_once_and_preserve_unusable_pairs():
    bars = [CASE, OLD, NEW, dict(CASE, ts_code="a.SZ"), dict(CASE, ts_code="b.SZ", vol=None)]
    attr = [CASE, OLD, NEW, dict(CASE, ts_code="c.SZ"), dict(CASE, ts_code="b.SZ")]
    result = venue_check(DAY, CASE["ts_code"], bars, attr)
    assert result["duplicate"] == [1, 1] and result["keys"] == 5
    assert result["case"]["gained"] and result["others"]["lost"]
    total = result["total"]
    assert total["checked"] == 2 and total["no_bar"] == total["no_rate_row"] == total["unusable"] == 1


@pytest.mark.parametrize("rows", [[CASE, CASE], [OLD, dict(NEW, vol=2)], [dict(CASE, trade_date="20151225")]])
def test_wrong_scope_and_repeated_record(rows):
    with pytest.raises(DataQualityError):
        cross_section(DAY, ".SZ", rows)
    with pytest.raises(DataQualityError):
        cross_section(DAY, ".SH", [CASE])
