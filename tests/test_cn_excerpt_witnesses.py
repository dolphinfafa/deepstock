"""Excerpt information adds a separate witness while the original full report stays unresolved."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_excerpt_witnesses as audit


def test_exact_day_native_excerpt_and_no_substitution(monkeypatch):
    path = next(iter(audit.EXCERPTS))
    raw = dict(issuer="002506", period="20120331", publication="20120426", amount="original")
    item = dict(issuer="002506", period="20120331", stamp="20120426", group="ocr_only", source=audit.pin(raw))
    short = dict(issuer="002506", period="20120331", day="20120426", publication=None,
                 unit=1, value="original", quarters=None)
    month = dict(code="002506.SZ", cutoff="20120427", normal=True, cause="ocr_only")
    monkeypatch.setattr(audit, "trace", lambda *_: dict(date=short["day"]))
    result = audit.review(dict(month, terms=dict(current=item)), dict(month, terms=dict(current=raw)), {path: short}, {})
    assert result["excerpt_only"] and not result["original_changed"]
    for bad in (dict(unit=100), dict(value="other"), dict(publication="20120425")):
        with pytest.raises(DataQualityError):
            audit.check_term("current", raw, item, month["cutoff"], {path: dict(short, **bad)}, {})
    with pytest.raises(DataQualityError):
        audit.check_term("current", raw, item, "20120426", {path: short}, {})


def test_earlier_day_remains_distinct_and_annual_conflict_is_flagged(monkeypatch):
    raw = dict(issuer="000587", period="20191231", publication="20200501", amount="x")
    pending = dict(issuer="000587", period="20191231", stamp="20200501", group="earlier_day", source=audit.pin(raw))
    short = dict(issuer="000587", period="20191231", day="20200430", publication=None, unit=1, value="x")
    monkeypatch.setattr(audit, "trace", lambda *_: dict(date=short["day"]))
    v = audit.check_term("annual", raw, pending, "20200529", {audit.SUMMARY: short}, {})
    assert v["quarter_conflict"] and not v["same_day"] and v["matched"]
    short["day"] = "20200429"
    with pytest.raises(DataQualityError, match="directory"):
        audit.check_term("annual", raw, pending, "20200529", {audit.SUMMARY: short}, {})
