"""Keep periodic SEC reports separate from the original 8-K decision."""
from datetime import date, timedelta

import pytest

from deepstock.data.store import DataQualityError
from deepstock.strategies.us.sec_events import sessions
from scripts.report_sec_periodic_coverage import (
    LAG, REVIEW, link_candidates, period_excerpt, read_tables, report, timing,
)


def test_periodic_audit_preserves_all_events_and_exclusions():
    data = report()
    all_rows = data["all"]
    assert all_rows["events"] == 200
    assert all_rows["matched"] == {"10-Q": 132, "10-K": 51}
    assert all_rows["unresolved"] == {"presentation": 3, "date_unclear": 6, "subsidiary": 1,
                                      "no_exhibit": 2, "preliminary": 4, "operations": 1}
    assert all_rows["timing"] == {"earlier_date_possible": 17, "same_day_possible": 23,
                                  "later_day": 89, "missed_clock": 54}
    assert all_rows["possible"] == {"10-Q": 32, "10-K": 8}
    assert all_rows["acceptance_vs_results"] == {"before": 9, "after": 174}
    assert (all_rows["later_filing_date"], all_rows["later_filing_date_possible"]) == (13, 7)
    assert [sum(x["possible"].values()) for x in data["quarters"]] == [8, 12, 11, 9]
    assert data["guidance"]["events"] == 32 and data["guidance"]["possible"] == {"10-Q": 4}
    assert not data["orders_authorized"] and not data["historical_delivery_verified"] and data["trials_run"] == 0


@pytest.mark.parametrize("day", [date(2024, 2, 2), date(2024, 7, 31)])
def test_clocks_require_strict_cutoff_and_filing_day(day):
    threshold = sessions.decision_cutoff(day) - LAG
    old = threshold - timedelta(days=1)
    assert timing(threshold, day, day, old) == ("missed_clock", False, "after")
    assert timing(threshold - timedelta(seconds=1), day, day, old) == ("same_day_possible", False, "after")
    assert timing(old, day, day, old) == ("same_day_possible", True, "equal")
    assert timing(old, day + timedelta(days=1), day, threshold) == ("later_day", True, "before")
    assert timing(old, day - timedelta(days=1), day, threshold) == ("earlier_date_possible", False, "before")
    with pytest.raises(DataQualityError):
        timing(threshold.replace(tzinfo=None), day, day, old)
    with pytest.raises(DataQualityError):
        timing(threshold, day - timedelta(days=1), day, old)


def test_reports_require_same_issuer_exact_period_and_unique_original():
    event = dict(cik=1, accession="a", form="8-K", primary_document="a.htm",
                 filing_date="2024-02-22", acceptance_at="2024-02-22T16:30:00+00:00")
    original = dict(event, accepted=event["acceptance_at"])
    d = "2023-12-30"
    annual = dict(original, form="10-K", report_date=d, accession="b", primary_document="b.htm")
    rows = [original, annual, dict(annual, cik=2), dict(annual, form="10-K/A"),
            dict(annual, report_date="2023-12-31"), dict(annual, filing_date="2025-01-02")]
    assert link_candidates(event, rows, d) == [annual]
    assert link_candidates(event, rows, "") == []
    assert link_candidates(event, rows, "2023-12-29") == []
    assert len(link_candidates(event, rows + [dict(annual, accession="c")], d)) == 2
    for altered in [rows[1:], rows + [original], [dict(original, primary_document="other.htm")]]:
        with pytest.raises(DataQualityError):
            link_candidates(event, altered, d)


def test_period_dates_preserve_split_headers_and_year():
    checks = [("Sep. 28, 2024", "period"), ("9/28/24", "numeric_date"), ("9/28/2024", "numeric_date"),
              ("September 28, September 30, (in millions) 2024 2023", "statement")]
    for value, kind in checks:
        text = "End " + value
        assert len(period_excerpt(text, "2024-09-28", 4, kind)) == 64
        for day, offset in [("2024-09-28", -1), ("2024-09-02", 4), ("2022-09-28", 4), ("2024-09-28", 1)]:
            with pytest.raises(DataQualityError):
                period_excerpt(text, day, offset, kind)
    with pytest.raises(DataQualityError):
        period_excerpt("September 28, September 30, 2024", "2024-09-28", 0, "period")


def test_period_audit_detects_edited_review_and_partial_native_request(tmp_path):
    paper = tmp_path / "periods.csv"
    paper.write_bytes(REVIEW.read_bytes().replace(b"preliminary", b"period", 1))
    with pytest.raises(DataQualityError):
        read_tables(review=paper)
    with pytest.raises(DataQualityError):
        report(root=tmp_path)
