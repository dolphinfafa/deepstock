"""Count every positive-date match once without concealing multiple candidates."""
import pytest

from scripts.report_cn_control_publication_balance import checks, counts, dated


@pytest.mark.parametrize("day,stage", [
    ("20140306", "before"), ("20140307", "published"), ("20140310", "between"), ("20140311", "listing"),
    ("20140514", "before_distribution"), ("20140515", "distribution_day"),
    ("20140522", "distribution_pending"), ("20140523", "new_basis"),
])
def test_boundary(day, stage):
    assert dated(day) == stage


def test_only_add_if_previously_outside_both():
    other = dict(rates=dict(first="out", wide="edge", second="out"))
    old = dict(observations=dict(x=other), different=True)
    values = dict(first="in", wide="edge", second="out")
    r = checks("20140311", [0], dict(a=[1], b=[0]), old, dict(checks={}), dict(a=values, b=values))
    data = counts(dict(records=[r, dict(status="absent")]))
    assert r["exact"] == ["b"] and r["edges"] == 2
    g = data["all"]
    assert g["days"] == g["first_union"] == g["first_additional"] == g["wide_union"] == 1
    assert g["wide_additional"] == g["second_union"] == 0
    assert g == data["listing"] == data["different"]
