"""Use a later previous-close field only as an observation about the earlier daily records."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_paired_next_reference import bands, reference, resolve


TODAY = dict(open=11, high=12, low=9, pre_close=11, close=10)
LIMITS = dict(up_limit=11, down_limit=9)


def test_reference_and_band_check_preserve_original_alternatives():
    r = reference(TODAY, 11000000, 1, {"pre_close": 10}, "1.000", LIMITS)
    assert r["different"] and r["inside"] and r["fields"] == ["open", "pre_close"]
    assert r["daily"] and not r["indicator"]
    assert r["daily_bands"] == [10] and not r["indicator_bands"]


@pytest.mark.parametrize("factor,following,reason", [(1, None, "absent"), (None, {"pre_close": 10}, "missing_factor"),
    (2, {"pre_close": 5}, "changed_factor"), (1, {"pre_close": None}, "missing_reference")])
def test_never_use_a_changed_or_missing_next_basis(factor, following, reason):
    info = reference(TODAY, 10000000, 1, following, factor, LIMITS)
    assert info["state"] == reason and "daily" not in info


def test_round_whole_band_price_at_half_fen():
    assert bands(10050000, 1106, 905) == [10]
    assert bands(10050000, 1106, 904) == []
    assert bands(10000000, 1050, 950) == [5]


def test_alias_collision_on_current_observation_fails():
    data = {("d", "daily", n): {"close": i} for i, n in enumerate(["a", "b"])}
    with pytest.raises(DataQualityError):
        resolve(data, "d", "daily", ["a", "b"], ["close"])
