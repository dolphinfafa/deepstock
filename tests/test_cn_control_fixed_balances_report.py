"""Compare interval membership with the direct rational predicate, including ties and zeros."""
from random import Random

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_control_fixed_balances import BITS, bands, comparisons, intervals, membership, rates
from scripts.report_cn_paired_share_quantities import fit


@pytest.mark.parametrize("places,precision", [(4, 4), (6, 4), (6, 6)])
def test_integer_boundaries_and_random_scales(places, precision):
    rng = Random(1317)
    probes = [(1, n) for n in (1, 2, 7, 100, 2000000, 200000000, (1 << BITS)-1)]
    probes += [(rng.randrange(1, 10**9), rng.randrange(2, 10**11)) for _ in range(75)]
    for volume, n in probes:
        center = volume*100*10**places//n
        for rate in {0, center, center+1, center+51}:
            ranges = bands(volume, rate, places, precision)
            for candidate in (max(1, n-1), n, min((1 << BITS)-1, n+1)):
                assert membership(intervals(candidate), ranges) == fit(volume, candidate, rate, places, precision)


def test_precisions_and_duplicate_candidates_remain_independent():
    sample = intervals(2_000_000)
    r = comparisons((1, 1), (1, 100), dict(left=sample, right=sample))
    assert r["left"] == r["right"] == rates((1, 1), (1, 100), 2_000_000)
    assert r["left"] == dict(first="edge", wide="edge", second="out")


def test_overlaps_and_shrunken_scope():
    path = intervals(81)
    with pytest.raises(DataQualityError):
        membership(path, {path[1]: "in", path[3]: "edge"})
    with pytest.raises(DataQualityError):
        membership(path[:-1], {})
    for sample in ((0, 0, 4, 4), (1, -1, 6, 6), (1, 1, 4, 6), (True, 2, 4, 4)):
        with pytest.raises(DataQualityError):
            bands(*sample)
