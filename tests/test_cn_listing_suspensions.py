"""Only ex-post coverage attribution. This evidence cannot set strategy inputs."""
from collections import Counter

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_anchor_suspensions import disclosures, reconcile


def test_reviewed_intervals_and_disputed_halts_stay_separate():
    rows = disclosures()
    assert len(rows) == 46 and len({r["symbol"] for r in rows}) == 45
    assert Counter(r["stop_type"] for r in rows) == {"resumption": 33, "delisting": 2, "coverage_limit": 11}
    by_day = {"20110131": 31, "20120131": 24, "20151231": 2, "20201231": 9}
    cases = {day: {"a": [r["symbol"] for r in rows if r["suspended_from"] <= day < r["stop_exclusive"]],
                   "b": [], "reference": []} for day in by_day}
    result = reconcile(cases, rows)
    assert result["matched_absences"] == 66
    assert {k: v["matched_absences"] for k, v in result["dates"].items()} == by_day
    assert result["input_changes"] == 0 and result["retrospective_only"] and result["holdout_locked"]
    assert not result["returns_evaluated"] and not result["strategy_input_approved"]
    assert "600634.SH" in cases["20120131"]["a"] and "600634.SH" in cases["20201231"]["a"]


def test_refuse_overlap_missing_extra_disputed_or_resumed_cases():
    row = {"symbol": "600001.SH", "suspended_from": "20110131", "stop_exclusive": "20120131",
           "stop_type": "resumption", "source": "https://example.org/public", "follow_up": ""}
    code = row["symbol"]
    start = {"a": [code], "b": [], "reference": []}
    stop = {"a": [], "b": [], "reference": []}
    cases = {"20110131": start, "20120131": stop}
    assert reconcile(cases, [row])["matched_absences"] == 1
    for source, intervals in ((cases, []), (cases, [row, row]), ({"20120131": stop}, [row]),
                              ({**cases, "20120131": start}, [row]),
                              ({"20110131": {**start, "b": [code]}}, [row]),
                              (cases, [{**row, "stop_exclusive": "20210102"}])):
        with pytest.raises(DataQualityError):
            reconcile(source, intervals)
