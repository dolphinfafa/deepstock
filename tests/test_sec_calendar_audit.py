"""Synthetic tests for the one-time date comparison. No market values are used."""
from datetime import date
import gzip

import pandas as pd
import pytest

from deepstock.data.store import DataQualityError
from scripts import audit_sec_event_calendar as review


def test_guard_accounts_for_overlaps_fixed_centers_and_both_boundaries():
    days = list("abcdefghijk")
    assert review.guard_changes(days, {"c", "e"}, {"d", "e"}, ["a", "g"], guard=1, radius=1) == {
        "added": ["b"], "removed": [], "centers": 1}
    assert review.guard_changes(days, {"a"}, {"k"}, ["f"], guard=1, radius=2) == {
        "added": [], "removed": [], "centers": 0}
    assert review.guard_changes(days, {"a"}, {"k"}, ["f"], guard=1, radius=5) == {
        "added": ["a", "b"], "removed": ["j", "k"], "centers": 1}


def test_calendar_check_only_observes_development_dates_and_existing_identifiers():
    dates = [d.isoformat() for d in review.sessions.sessions_between(date(2018, 11, 1), date(2019, 2, 1))]
    event = {"accession": "A", "symbol": "S", "form": "8-K", "items": "5.02",
             "acceptance_at": "2018-12-21T23:00:00+00:00", "sec_public_at": "2018-12-24T11:00:00+00:00",
             "filing_date": "2018-12-24", "session": "2018-12-24"}
    selected = {"H2": pd.DataFrame([{"accession": "B", "symbol": "S", "session": "2018-11-01"}]),
                "H3": pd.DataFrame(columns=["accession", "symbol", "session"])}
    result = review.compare([{"session": "2014-12-26"}, event, {"session": "2025-01-02"}], selected, dates)
    assert result["events"] == 1 and result["draws"] == 0 and result["holdout_locked"]
    assert result["timing_changes"] == [{"items": "5.02", "filing_date": "2018-12-24",
                                          "old": "2018-12-24", "new": "2018-12-26"}]
    assert result["control_date_changes"] == {"H2": [
        {"added": ["2018-12-10"], "removed": ["2019-01-10"], "centers": 1}]}
    assert result["selected_overlaps"] == {"H2": 0, "H3": 0}
    assert event["session"] == "2018-12-24"


def test_refuse_unpinned_input_and_incomplete_benchmark(tmp_path):
    path = tmp_path / review.EVENTS
    path.write_bytes(b"wrong")
    with pytest.raises(DataQualityError, match="Unexpected study evidence"):
        review.audit(tmp_path)
    with gzip.open(path, "wt", encoding="utf-8") as stream:
        stream.write("date,ignored\n2015-01-02,ignored\n")
    with pytest.raises(DataQualityError, match="benchmark dates"):
        review.entry_dates(path)
