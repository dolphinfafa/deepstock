"""C1 absence coverage is only assessed after the effective date and both publication clocks."""
import numpy as np
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_activity_masks import checked
from scripts.report_cn_turnover_suspensions import (
    ABSENT, BASIC, FLAGS, HALT, LABELS, POSITIVE, SCENARIOS, ZERO, assessment, classify, clock, denominators,
    profile, window,
)


def test_strict_boundary_and_later_confirmation_separate():
    d = clock("20201023", "20201030", "20201023", None, ["press"])
    assert d == dict(daily_issuer=False, cutoff_issuer=True, earlier_notes=False, press=True)
    later = clock("20201023", "20201030", "20201030", None, [])
    assert not any(later.values())
    prior = clock("20201023", "20201023", "20201022", None, [])
    assert all(prior.values())


def test_issuer_notes_do_not_change_original():
    d = clock("20100104", "20100105", "20100105", "20090430", [])
    assert d["earlier_notes"] and d["press"] and not d["daily_issuer"] and not d["cutoff_issuer"]
    with pytest.raises(DataQualityError):
        clock("20100104", "20100104", "20100105", "20100104", [])
    with pytest.raises(DataQualityError):
        clock("20100104", "20100103", "20100104", None, [])


@pytest.mark.parametrize(("observations", "n", "status"), [
    ([ABSENT, POSITIVE], 0, "missing"), ([ABSENT, POSITIVE], 1, "positive"),
    ([ABSENT, ABSENT], 1, "missing"), ([ABSENT, ABSENT], 2, "no_positive"),
    ([HALT, ABSENT, ZERO], 1, "no_positive"),
])
def test_supported_history_is_not_always_positive(observations, n, status):
    assert classify(observations, n) == status


@pytest.mark.parametrize(("observations", "n"), [
    ([HALT, ABSENT], 2), ([BASIC, ABSENT], 1), ([ABSENT, 0], 1), ([POSITIVE], 0)
])
def test_other_failure_cannot_be_resolved(observations, n):
    with pytest.raises(DataQualityError):
        classify(observations, n)


def setup_window():
    days = [f"202001{i:02d}" for i in range(1, 22)]
    states = np.array([[HALT], [ABSENT], [ABSENT]] + [[POSITIVE]] * 18, dtype=np.uint8)
    flags = np.zeros_like(states, dtype=np.uint16)
    flags[12, 0] = FLAGS["rate"]
    r = [20, days[-1], "X", POSITIVE, {LABELS[ABSENT]: 2, LABELS[POSITIVE]: 18}, {"rate": 1}]
    receipts = {(1, 0): (0, days[1], None, ["notice"]), (2, 0): (0, days[1], None, [])}
    return r, days, {"X": 0}, states, flags, receipts, {20}


def test_inclusive_cutoff_and_history_flags():
    data = setup_window()
    states = data[3].copy()
    item, keys = window(*data)
    assert np.array_equal(states, data[3]) and keys == [(1, 0), (2, 0)]
    assert item["supported"] == dict(daily_issuer=1, cutoff_issuer=2, earlier_notes=1, press=2)
    result = profile([item])
    assert result["daily_issuer"]["open_slots"] == 1
    assert result["press"]["positive"] == result["cutoff_issuer"]["positive"] == 1
    assert result["original_flags"] == {"rate": 1}
    assert result["quoted_zero"] == 0
    assert result["at_cutoff"] == 0


def test_duplicate_uses_count_once_in_distinct():
    item, _ = window(*setup_window())
    stats = profile([item, dict(item, day="20200228")])
    assert stats["daily_issuer"]["distinct_open"] == 1 and stats["daily_issuer"]["open_slots"] == 2


def test_keep_other_gaps_and_zero_denominators():
    item, _ = window(*setup_window())
    zero = dict(item, width=250, outcome={k: "no_positive" for k in SCENARIOS})
    summary = denominators([zero])
    assert all(r["long_without_positive"] == 1 for r in summary.values())
    old = dict(groups={"250": {"mature": {"windows": dict(incomplete=4, zero_only=3),
                                          "sources": {"listing_gap": 1}}}})
    report = assessment(old, 250, [item], {"mature": None})["mature"]
    assert report["cutoff_issuer"]["remaining_incomplete"] == 3
    assert report["daily_issuer"]["remaining_incomplete"] == 4
    assert report["cutoff_issuer"]["total_no_positive"] == 3


def test_modified_grid_or_counts_blocked():
    data = setup_window()
    with pytest.raises(DataQualityError):
        checked(*(data[i] for i in range(1, 5)))
    data[4][12, 0] = 0
    with pytest.raises(DataQualityError):
        window(*data)
