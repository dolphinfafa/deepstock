"""Synthetic EDGAR filing-day distance checks. An amendment with no date never passes vacuously."""
from datetime import date

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_us_pilot_lookback import claim, coverage, curve, limits, span


def test_rolling_and_startup_on_opposite_sides_of_a_weekend():
    cite = dict(day="2026-12-03", in_window=False, business=True, verb="filed", explicit=True, matches=[])
    result = claim(cite, date(2026, 12, 7))
    assert result["startup"] == 1 and result["rolling"] == 2
    assert result["calendar_before"] == 1 and result["calendar_elapsed"] == 4
    inside = claim(dict(cite, day="2026-12-04", in_window=True), date(2026, 12, 7))
    assert inside["startup"] == 0 and inside["rolling"] == 1
    for bad in [dict(verb="dated"), dict(explicit=False), dict(in_window=True), dict(business=False),
                dict(day="2026-12-09", in_window=True)]:
        with pytest.raises(DataQualityError):
            claim(dict(cite, **bad), date(2026, 12, 7))


def test_closed_date_does_not_roll_and_ordinary_day_may_be_same_day():
    end = date(2026, 12, 28)
    assert span(date(2026, 12, 24), end) is None
    assert span(date(2026, 12, 25), end) is None
    assert span(date(2026, 12, 23), end) == 1
    assert span(end, end) == 0
    with pytest.raises(DataQualityError):
        span(end, date(2026, 12, 27))


def test_all_references_and_partial_coverage_are_distinct():
    rows = [dict(cited=[dict(rolling=3), dict(rolling=6)]), dict(cited=[]),
            dict(cited=[dict(rolling=None)]), dict(cited=[dict(rolling=1)])]
    assert coverage(rows, "rolling", 3) == dict(days=3, all=1, any=2, partial=1, single=1, dates=2)
    assert curve(rows, "rolling")[-1]["all"] == 2
    for clock, width in (("other", 2), ("rolling", -1), ("startup", True)):
        with pytest.raises(DataQualityError):
            coverage(rows, clock, width)


def test_shared_dates_keep_issuer_and_form_counts_distinct():
    date_ref = dict(day="2026-12-03", in_window=False, business=True, verb="filed", explicit=True, matches=[])
    row = dict(linked=False, cited=[claim(date_ref, date(2026, 12, 7))], earlier=1, inside=0, cik=1,
               hrefs=1, known_href=False, period_before=False)
    group = limits([row, row, dict(row, cik=2)])
    assert (group["documents"], group["prior_dates"], group["prior_issuer_dates"]) == (3, 1, 2)
    assert group["maximum"]["rolling"] == 2


def test_lookback_uses_the_archive_digest_and_rejects_changes_before_writing(tmp_path, monkeypatch):
    from scripts import report_us_pilot_lookback as study

    packet = dict(groups={"all": {"documents": 3}}, **study.GUARDS)
    key = study.preserve(tmp_path, "lookback", packet, save=False)
    assert key != study.pin(packet)
    monkeypatch.setattr(study, "FOLDER", tmp_path)
    monkeypatch.setattr(study, "review", lambda: packet)
    monkeypatch.setattr(study, "PROOF", key)
    assert study.report()["proof"] == key and not list(tmp_path.iterdir())
    assert study.report(save=True)["proof"] == key
    assert study.locked(tmp_path / "lookback", key) == packet
    packet["groups"]["all"]["documents"] += 1
    with pytest.raises(DataQualityError, match="lookback"):
        study.report(save=True)
    assert len(list((tmp_path / "lookback").iterdir())) == 1
