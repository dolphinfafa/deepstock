"""Unit samples for overlapping gaps and mixed financial evidence."""
import numpy as np
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_component_profiles as report
from scripts.report_cn_turnover_windows import ABSENT, HALT, POSITIVE, ZERO


def bits(*values):
    return np.array(values, dtype=bool)


def test_separate_original_and_current_gaps():
    rows = [["A", "1", "absent", "none", ""], ["B", "1", "same_period_addition", "none", "label"],
            ["C", "1", "new_gap", "none", ""], ["D", "1", "original_complete", "difference", ""],
            ["E", "1", "advanced_period", "difference", ""]]
    entries = [["A", "1", ["former_original", False, "former_periods_verified"], []],
               ["B", "1", ["two_readers", False, ""], []], ["C", "1", ["same_day", False, "no_prior_annual"], []],
               ["D", "1", [], ["opposite", "same_sign", "open", False, "x"]],
               ["E", "1", ["other", False, ""], ["different", "opposite", "new_conditional", False, "y"]]]
    result = report.categories(rows, entries)
    expected = {"original_gap": [0, 1], "still_missing": [0, 2], "annual": [2], "documentary": [0],
                "candidate": [1], "advance": [4], "changed_sign": [4], "changed_conditional": [4],
                "interim_opposite": [3], "linked_open": [3]}
    assert all(np.flatnonzero(result[k]).tolist() == v for k, v in expected.items())
    for bad in (entries[:-1], entries + entries[:1], entries + [["F", "1", [], []]]):
        with pytest.raises(DataQualityError):
            report.categories(rows, bad)


def test_risk_does_not_supply_a_quote():
    states = [[1, POSITIVE, 0, 1], [2, HALT, 0, 1], [3, ABSENT, 0, 2], [4, ZERO, 0, 0], [6, POSITIVE, 0, 1]]
    rows = [[None] * 5 + v for v in states]
    result = report.conditions(rows)
    assert np.flatnonzero(result["normal_quoted"]).tolist() == [0, 4]
    assert np.flatnonzero(result["unquoted"]).tolist() == [1, 2]
    assert np.flatnonzero(result["unknown_quoted"] & result["conflict"]).tolist() == [3]
    rows[0][6] = HALT
    with pytest.raises(DataQualityError):
        report.conditions(rows)


def test_overlapping_checks_count_only_once():
    fields = {k: np.arange(5) == i for i, k in enumerate(report.CLASSES)}
    flags = {k: bits(0, 0, 0, 1, 1) for k in report.CHECKS}
    issues = {k: bits(0, 1, 0, 1, 0) for k in ("original_gap", "still_missing", "changed_sign", "four_open", "candidate")}
    r = report.audit(fields, flags, issues, np.ones(5, dtype=bool))
    assert (r["both_missing"], r["either_missing"], r["denominator_or_gap"]) == (1, 4, 4)
    assert r["complete_checked"] == r["complete_broad"] == 1
    assert r["with_objections"] == r["rows"] == 5
    with pytest.raises(DataQualityError):
        report.audit(dict(fields, invalid=bits(1, 1, 0, 0, 0)), flags, issues, np.ones(5, dtype=bool))


def test_little_endian_flags_do_not_include_future_checks():
    dual = {w: {"rate": bits(1, 0)} for w in (20, 250)}
    data = {(w, m): {"positive": bits(0, 1)} for w in dual for m in report.MODES}
    rows = [["a", "1"], ["b", "1"]]
    r = report.trace(rows, {"quote": bits(1, 0)}, {"gap": bits(0, 1)}, data, dual)
    assert r["fields"][:2] == ["cutoff/quote", "earnings/gap"]
    assert [bytes.fromhex(v)[0] & 3 for v in r["entries"]] == [1, 2]
    with pytest.raises(DataQualityError):
        report.trace(rows, {"later_limit": bits(1, 0)}, {}, data, dual)
