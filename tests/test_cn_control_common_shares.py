"""Exact common feasibility differs from a set of single-day calculations."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_control_common_shares as check


@pytest.mark.parametrize("strict", [True, False])
def test_range_and_rounding_against_small_exhaustive_grid(strict):
    for amount in (1, 2, 4, 9):
        for rate in (0, 5, 15001, 20000, 12500, 8000, 48000):
            span = check.joint([(amount, rate)], 4, strict=strict)
            for n in range(1, 251):
                delta = abs(2*amount*100*10000-2*rate*n)
                expected = delta < n if strict else delta <= n
                assert bool(span and span[0] <= n <= span[1]) == expected


def test_compatible_and_incompatible_days():
    assert check.joint([(1, 1000000), (2, 2000000)], 4, strict=True) == (1, 1)
    assert check.joint([(1, 1000000), (2, 1000000)], 4, strict=False) is None
    inclusive = check.joint([(1, 1)], 4, strict=False)
    strict = check.joint([(1, 1)], 4, strict=True)
    assert strict[1]+1 == inclusive[1] == 2000000
    with pytest.raises(DataQualityError):
        check.joint([], 6, strict=False)


def test_overlap_including_containment_and_touching():
    sample = dict(low=check.intervals(100), high=check.intervals(105), blocks=check.range_labels(100, 105))
    for span in [(100, 100), (105, 114), (98, 128), (101, 103)]:
        assert check.overlap(span, sample)
    for span in [None, (1, 99), (106, 106)]:
        assert not check.overlap(span, sample)
