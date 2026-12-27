"""A coarse interval touching the same bucket as a share reference proves no exact equality."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_paired_distributions import BUCKET, MAX_BINS, compare, interval, position, reference
from scripts.report_cn_turnover_controls import band


def test_same_resolution_recovers_the_original_integer_bounds():
    for power in (4, 6):
        for n, r in ((12345, 456), (1, 10), (1, 10000001), (999999, 1)):
            assert interval(n, r, power, power) == band(n, r, power)
    assert interval(100, 50, 6, 4) is None
    with pytest.raises(DataQualityError):
        interval(10, 100, 4, 6)


def test_alternative_rate_retains_its_precise_center():
    volume, rate = 12000, 400049
    low, high = interval(volume, rate, 6, 4)
    assert [low, high] != band(volume, 4000, 4)
    for v, expected in ((low-1, False), (low, True), (high, True), (high+1, False)):
        assert (abs(v*rate - volume*10**8) <= 50*v) == expected


def test_same_bucket_preserves_indeterminacy_and_handles_a_wide_interval():
    key, day, role = "601126", "20201023", "payable"
    number = 4 * BUCKET + 7
    proof = reference(key, day, role, number)
    def test(bounds):
        return position(key, role, proof[1], bounds)
    assert test([number+1, number+2]) == "boundary"
    assert test([4*BUCKET, 5*BUCKET-1]) == "inside"
    assert test([1, 4*BUCKET-1]) == "outside"
    assert test([1, MAX_BINS*BUCKET]) == "wide"
    assert test([4, 3]) == "empty" and test(None) == "unbounded"
    bounds = {"first": [number+1, number+2]}
    out = compare(key, role, proof, {"issued": number, "free": number+1}, bounds)
    assert out["equal"] == ["issued"] and out["positions"]["first"] == {"bucket": "boundary", "exact": False}
    assert compare(key, role, proof, {"free": number+1}, bounds)["positions"]["first"]["exact"] is None
