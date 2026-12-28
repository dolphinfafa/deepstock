"""Exercise issuer-day joins and distinct, separate review scopes."""
import pytest

from deepstock.data.store import DataQualityError

from scripts.report_cn_monthly_source_register import (
    BASIC, category, combine, describe, flags, indexed, reconcile, record_day, report, trace,
)


@pytest.mark.parametrize("a,b", [
    ("before_listing", "structure"), ("annual_same_day", "structure"), ("annual_later", "structure"),
    ("documentary", "documents"), ("documentary_caution", "documents"), ("historical_code", "market"),
    ("peer", "market"), ("additional", "market"),
])
def test_disjoint_meaning(a, b):
    assert category(a) == b
    with pytest.raises(DataQualityError):
        category("")


def test_issuer_and_cutoff_both_matter():
    rows = [("a", "d"), ("b", "d"), ("b", "e")]
    assert len(indexed(rows, (0, 1))) == 3
    with pytest.raises(DataQualityError):
        indexed(rows + [rows[1]], (0, 1))


def test_reconcile_no_future_flag_in_current():
    row = ["s", "d", "absent", "difference", False, 0, BASIC, False, True]
    manifest = {("s", "d"): row[:5]+[["cut_shares", "later_delay", "off"]]}
    later = {("s", "d"): ["later_delay", "off"]}
    now, after = reconcile(row, manifest, later)
    assert not manifest and not later and now == ["cut_shares"] and "off" in after
    result = flags(*row[2:5], now, after)
    assert result["incomplete"] and result["comparison"] and result["cutoff"]
    assert result["delay"] and result["delisted"] and not result["following"]
    with pytest.raises(DataQualityError):
        reconcile(row, {}, {})
    with pytest.raises(DataQualityError):
        reconcile(row, {}, {("s", "d"): ["cut_band"]})


def test_ages_and_renumbering():
    pos = {"20131114": 9, "20181226": 258}
    days = {}
    values = days, "001872.SZ", "20181226", "20131114"
    record_day(*values, 249, pos, "original", "master_only")
    record_day(*values, 249, pos, "secondary", "earlier")
    assert days["20131114"]["historical"] == "000022.SZ"
    with pytest.raises(DataQualityError):
        record_day(*values, 249, pos, "secondary", "later")
    with pytest.raises(DataQualityError):
        record_day(*values, 250, dict(pos, extra=259), "original", "master_only")
    with pytest.raises(DataQualityError):
        record_day(*values, 248, pos, "original", "master_only")


def test_calendar_joins_and_restricted_counts():
    code, d, t = "002564.SZ", "20140311", "20140331"
    positions = {d: 4, t: 19}
    first = dict(normal=True, original=dict(cutoff_issuer=False), window=[[0, 15], [1, 0]], paired=True)
    clocks = dict(later=[0, 0, 0], earlier=[1, 1, 1], unresolved=[1, 1, 0], same_day=[0, 0, 0])
    terms = [(code, d, "unresolved"), (code, t, "earlier")]
    evidence = combine((code, t), None, (first, dict(clocks=clocks)), [], terms, positions)
    entry = dict(issuer=code, cutoff=t, historical=code, **evidence)
    assert entry["reason"] == "peer" and not entry["original"]
    assert describe([entry])["today"] == [1, 1]
    assert describe([entry], unresolved=True)["today"] == [0, 0]
    assert describe([entry], unresolved=True)["single"] == 1
    clocks["earlier"][2] = 0
    with pytest.raises(DataQualityError):
        combine((code, t), None, (first, dict(clocks=clocks)), [], terms, positions)


def test_shared_day_is_one_use_per_window():
    a = dict(issuer="s", cutoff="t", days=[dict(day="x", age=19, original="issue", secondary="later")])
    b = dict(issuer="s", cutoff="u", days=[dict(day="x", age=20, secondary="later")])
    c = dict(issuer="z", cutoff="u", days=[])
    result = describe([a, b, c])
    assert result["unique_days"] == result["shared"] == 1
    assert result["short"] == [1, 1] and result["long"] == [2, 2] and result["single"] == 2


def test_trace_separates_dates_from_subsequent_issues(tmp_path):
    row = dict(issuer="a", cutoff="t", historical="b", retrospective={"following": ["off"]},
               days=[dict(day="p", age=2, historical="b", secondary="later")])
    data = dict(records=[row])
    value = trace(data, "b", "t")
    assert value == trace(data, "a", "t")
    assert value["observed_dates"] == [dict(day="p", age=2, historical="b")]
    assert value["retrospective_review"]["retrospective"] == row["retrospective"]
    assert not value["strategy_input_approved"] and value["holdout_locked"]
    with pytest.raises(DataQualityError):
        trace(data, "unknown", "t")
    with pytest.raises(DataQualityError):
        trace(dict(records=[row, row]), "a", "t")
    with pytest.raises(DataQualityError):
        report(tmp_path, symbol="b")
    with pytest.raises(DataQualityError):
        report(tmp_path, symbol="b", cutoff="t", save=True)
