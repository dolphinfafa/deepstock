import numpy as np
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_monthly_listing_edges import (
    ABSENT, HALT, OFF, POSITIVE, WITHHELD, ZERO, compare_state, positions, verify_publication,
)


DAYS = ["2019010"+str(i) for i in (2, 3, 4, 7, 8, 9)]


@pytest.mark.parametrize("kind", ["resumption", "delisting_trading"])
@pytest.mark.parametrize("state", [POSITIVE, ZERO])
def test_first_quote_can_follow_the_official_ending(kind, state):
    grid = np.array([HALT, ABSENT, ABSENT, HALT, HALT, state])
    marks = positions(DAYS, grid, DAYS[1], DAYS[3], kind)
    assert marks == dict(before=0, first=1, second=2, final=2, ending=3, next=4, quoted=5)
    grid[3] = state
    assert positions(DAYS, grid, DAYS[1], DAYS[3], kind)["quoted"] == 3


def test_left_and_right_censoring_supplies_no_exit():
    marks = positions(DAYS, np.full(6, ABSENT), "20180703", "20190110", "coverage_limit")
    assert [marks[k] for k in ("first", "second", "final")] == [0, 1, 5]
    assert all(marks[k] is None for k in ("before", "ending", "next", "quoted"))


def test_direct_delisting_requires_inactivity():
    states = np.array([HALT, ABSENT, ABSENT, OFF, OFF, OFF])
    assert positions(DAYS, states, DAYS[1], DAYS[3], "delisting")["quoted"] is None
    states[-1] = POSITIVE
    with pytest.raises(DataQualityError):
        positions(DAYS, states, DAYS[1], DAYS[3], "delisting")


@pytest.mark.parametrize("i,state", [(0, OFF), (1, HALT), (2, POSITIVE), (3, OFF), (4, ABSENT), (5, HALT)])
def test_no_gap_or_extra_quote_across_boundaries(i, state):
    grid = np.array([HALT, ABSENT, ABSENT, HALT, HALT, POSITIVE])
    grid[i] = state
    with pytest.raises(DataQualityError):
        positions(DAYS, grid, DAYS[1], DAYS[3], "resumption")


def test_quote_with_timing_and_band_issues_keeps_both():
    original = dict(kind="unknown_halt_timing", band=True)
    obs = dict(quote=True, open=False, limit=False, halt=False, rate=True, zero=False)
    result = compare_state(POSITIVE, WITHHELD, original, obs, None)
    assert result["withheld"] and result["band"] and not result["open"]
    for flag in obs:
        with pytest.raises(DataQualityError):
            compare_state(POSITIVE, WITHHELD, original, {**obs, flag: not obs[flag]}, None)
    with pytest.raises(DataQualityError):
        compare_state(POSITIVE, WITHHELD, original, obs, DAYS[0])


def test_listing_gap_has_no_zero_rate():
    obs = dict(quote=False, open=False, limit=False, halt=False, rate=False, zero=False)
    assert compare_state(ABSENT, 0, None, obs, DAYS[0])["notice"] == DAYS[0]
    with pytest.raises(DataQualityError):
        compare_state(ABSENT, 0, None, dict(obs, rate=True, zero=True), DAYS[0])


def test_next_session_publication_never_backfills_first_day():
    first = dict(day=DAYS[1], state="listing_gap", notice=None)
    second = dict(day=DAYS[2], state="listing_gap", notice=DAYS[1])
    assert verify_publication(first, second, DAYS[1], ["prior"]) == "same_day"
    assert first["notice"] is None
    assert verify_publication(dict(first, notice=DAYS[0]), second, DAYS[1], []) == "earlier"
    for bad in (DAYS[0], DAYS[2], None):
        with pytest.raises(DataQualityError):
            verify_publication(first, dict(second, notice=bad), DAYS[1], ["prior"])
    with pytest.raises(DataQualityError):
        verify_publication(first, second, DAYS[1], [])
