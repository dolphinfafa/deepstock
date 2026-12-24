"""Only ex-post coverage attribution. This evidence cannot set strategy inputs."""
from collections import Counter

import pytest

from deepstock.data.store import DataQualityError
from deepstock.research.portfolio.adapters.cn import status_exceptions
from scripts.report_cn_anchor_suspensions import disclosures, reconcile
from scripts import report_cn_listing_gaps as gaps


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


def test_supplement_extends_only_artificial_2015_bounds_and_keeps_old_pins(tmp_path, monkeypatch):
    original = disclosures()
    extra = gaps.supplement()
    rows = gaps.merge(original, extra)
    assert len(extra) == 30 and len(rows) == 74 and len({r["symbol"] for r in rows}) == 71
    assert Counter(r["stop_type"] for r in rows) == {
        "resumption": 47, "delisting": 4, "delisting_trading": 14, "coverage_limit": 9}
    assert {r["symbol"] for r in original if r not in rows} == {"000033.SZ", "600656.SH"}
    assert all(r["stop_exclusive"] == "20210101" for r in rows if r["stop_type"] == "coverage_limit")
    assert original == disclosures()
    path = tmp_path / "changed.csv"
    path.write_bytes(gaps.SUPPLEMENT.read_bytes() + b"\n")
    monkeypatch.setattr(gaps, "SUPPLEMENT", path)
    with pytest.raises(DataQualityError, match="Unreviewed"):
        gaps.supplement()


def test_disclosure_merges_reject_replacement_and_overlap():
    prior = disclosures()[0]
    new = gaps.supplement()[0]
    assert gaps.merge([prior], [new]) == [new]
    closed = {**prior, "stop_type": "delisting"}
    for original, change in ((closed, {}), (prior, {"suspended_from": "20150522"}),
                             (prior, {"stop_exclusive": "20151231"}), (prior, {"stop_type": "coverage_limit"}),
                             (prior, {"source": "file:///tmp/claim"}), (prior, {"follow_up": None})):
        with pytest.raises(DataQualityError):
            gaps.merge([original], [{**new, **change}])


def test_daily_reconciliation_checks_every_symbol_and_every_session():
    row = gaps.supplement()[0]
    other = "600001.SH"
    code = row["symbol"]
    days = ["20151231", "20160104", "20170524"]
    observed = [(days[0], {code}, set()), (days[1], {code}, {other}), (days[2], set(), set())]
    args = days, [disclosures()[0]], [row]
    summary = gaps.reconcile_days(*args, iter(observed))
    assert summary["by_year"] == {"2015": 1, "2016": 1, "2017": 0}
    assert summary["matched_absences"] == 2 and summary["separate_halt_disputes"] == 1
    assert summary["original_matches"] == summary["additional_matches"] == 1
    assert summary["retrospective_only"] and summary["input_changes"] == 0 and summary["holdout_locked"]
    assert not summary["strategy_input_approved"] and not summary["returns_evaluated"]
    for records in (observed[1:], observed[:-1], observed + observed[:1], observed[::-1],
                    [(days[0], {other}, set()), *observed[1:]], [(days[0], {code}, {code}), *observed[1:]],
                    [*observed[:2], (days[2], {code}, set())]):
        with pytest.raises(DataQualityError):
            gaps.reconcile_days(*args, records)
    for bad in ([days[2]], days + ["20210104"], [*days, days[-1]]):
        with pytest.raises(DataQualityError):
            gaps.reconcile_days(bad, [], [row], [(d, set(), set()) for d in bad])


def test_daily_exceptions_distinguish_aliases_confirmed_halts_and_disputes():
    day = "20120131"
    master = {"001914.SZ", "600000.SH", "600001.SH", "600002.SH"}

    def entry(code, kind="S"):
        return {"ts_code": code, "trade_date": day, "suspend_type": kind, "suspend_timing": ""}

    daily = [{"ts_code": "000043.SZ", "trade_date": day}]
    halts = [entry("000043.SZ"), entry("600000.SH"), entry("600001.SH"), entry("600001.SH", "R")]
    absent, disputed = status_exceptions(day, master, master, daily, halts)
    assert absent == {"600001.SH", "600002.SH"} and disputed == {"001914.SZ"}
    with pytest.raises(DataQualityError):
        status_exceptions(day, master, master - {"001914.SZ"}, daily, halts)
