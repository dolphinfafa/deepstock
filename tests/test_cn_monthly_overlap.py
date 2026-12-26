"""Monthly evidence counts use the original time boundary. There is no position or price input."""
from collections import Counter

import numpy as np
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_monthly_overlap as audit


@pytest.mark.parametrize("left,missing,right,gap,expected", [
    (None, None, None, None, "absent"),
    ("20150331", 1, "20150331", 0, "same_period_addition"),
    ("20150331", 1, "20150630", 0, "new_period_addition"),
    ("20150331", 0, "20150630", 0, "advanced_period"),
    ("20150331", 0, "20150630", 1, "new_gap"),
    ("20150331", 1, "20150331", 1, "still_incomplete"),
    ("20150331", 0, "20150331", 0, "original_complete")])
def test_clock_never_falls_back_to_the_previous_complete_period(left, missing, right, gap, expected):
    assert audit.fiscal(left, missing, 0, right, gap, 0, 0) == expected


@pytest.mark.parametrize("patch", [{0: None}, {3: "20141231"}, {2: 1}, {5: 1}, {6: 1}])
def test_conflict_changed_published_value_or_backward_period_stops_the_replay(patch):
    args = ["20150331", 1, 0, "20150331", 0, 0, 0]
    for key, val in patch.items():
        args[key] = val
    with pytest.raises(DataQualityError):
        audit.fiscal(*args)


def observations(states, bands, flags=None, ticker="000001.SZ"):
    dates = ["20200930", "20201009", "20201012", "20201013", "20201014", "20201015"]
    st = np.array(flags or [1] * 6)[:, None]
    return audit.attributes(ticker, dates, 0, 0, st, np.array(states)[:, None], np.array(bands)[:, None])


def test_repeated_future_dispute_and_band_are_one_issue_in_the_month():
    tags = observations([2, 4, 5, 6, 1, 1], [0, 1, 1, 0, 0, 0])
    assert tags == {"cut_halt", "later_dispute", "later_delay", "later_band"}
    totals = Counter()
    audit.tally(totals, tags)
    assert totals["later_withheld_and_band"] == totals["later_withheld_or_band"] == 1
    assert totals["later_withheld"] == totals["later_dispute"] == totals["later_exception"] == 1
    assert totals["either_window"] == 1 and not totals["both_windows"] and not totals["cut_exception"]


def test_confirmed_halt_and_known_delay_are_separate_from_missing_evidence():
    tags = observations([6, 2, 0, 0, 0, 0], [0] * 6, [1, 1, 0, 0, 0, 0])
    assert tags == {"cut_delay", "later_halt", "off"}
    totals = Counter()
    audit.tally(totals, tags)
    assert totals["cut_withheld"] == 1 and not totals["either_window"]
    with pytest.raises(DataQualityError):
        observations([0] * 6, [0] * 6)
    with pytest.raises(DataQualityError):
        observations([2] * 6, [0, 0, 1, 0, 0, 0])
    with pytest.raises(DataQualityError):
        observations([1] * 5 + [0], [0] * 5 + [1])


def test_unknown_treatment_and_share_contradiction_are_dated_separately():
    first = observations([3, 3, 1, 1, 1, 1], [0] * 6, [0, 1, 1, 1, 0, 1])
    assert first == {"cut_listing", "later_listing", "cut_risk", "later_risk"}
    second = observations([1] * 6, [0] * 6, ticker="603882.SH")
    assert second == {"cut_shares", "later_shares"}
    totals = Counter()
    audit.tally(totals, first)
    audit.tally(totals, second)
    assert totals["both_windows"] == totals["either_window"] == totals["months"] == 2
    assert totals["cut_risk"] == totals["cut_listing"] == totals["cut_shares"] == 1
