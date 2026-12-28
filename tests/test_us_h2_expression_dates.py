"""Synthetic date syntax must not turn plans or partial calendars into completed exits."""
from datetime import date

import pytest

from deepstock.data.store import DataQualityError
from scripts.us_h2_expression_dates import MENTIONS, ROLES, attach, describe, parse, scope


@pytest.mark.parametrize("phrase,quality,when", [
    ("February 29, 2024", "valid", "2024-02-29"), ("February 29, 2023", "invalid", None),
    ("Feb. 29", "year_missing", None), ("June 31", "invalid", None), ("March 1st 2023", "valid", "2023-03-01"),
    ("2024-03-15", "valid", "2024-03-15"), ("2024-13-01", "invalid", None),
    ("09/10/2024", "ambiguous", None), ("01-01-2024", "valid", "2024-01-01"),
    ("30/04/2024", "valid", "2024-04-30"), ("31/04/2024", "invalid", None),
    ("05/01/24", "short_year", None), ("2023", "year_only", None),
])
def test_explicit_date_only(phrase, quality, when):
    status, value = parse(MENTIONS.fullmatch(phrase))
    assert (status, value.isoformat() if value else None) == (quality, when)


ANCHORS = date(2024, 3, 3), date(2024, 3, 1)


@pytest.mark.parametrize("tail,tag,valid", [
    (", effective on March 2, 2024", "after_effective", True),
    (" effective as of 2024-03-02", "after_effective", True),
    (" on March 2, 2024", "after_role_on", True),
    (", effective upon appointment of a successor prior to March 2, 2024", "time_limit", False),
    (", effective upon appointment of a successor effective March 2, 2024", "succession_context", False),
    (", effective upon a vote March 2, 2024", "conditional", False),
    (" for fiscal year ended March 2, 2024", "fiscal_reference", False),
    (" at the close of business March 2, 2024", "other_following", False),
])
def test_attachment_and_two_clocks(tail, tag, valid):
    item, dates = describe("role"+tail, 0, 4, *ANCHORS)
    m, = item["mentions"]
    assert m["kind"] == tag and m["report"] == "after" and m["filed"] == "before"
    assert item["attached"] == bool(dates) == valid


def test_quote_edges_never_supply_an_adjacent_date():
    text = "On March 3, 2024, A will resign as CFO effective March 8, 2024."
    begin, end = text.index("will"), text.index(" effective")
    matched, _ = scope(text, ANCHORS, begin, end)
    row, = matched["cfo"]
    assert row["cut"] and row["extended_changed"] and not row["mentions"]
    full, _ = scope(text, ANCHORS)
    other, = full["cfo"]
    assert other["multiple"] and other["distinct"] and other["attached"]
    assert other["mentions"][0]["kind"] == "preceding"


def test_immediate_and_missing_year():
    item, dates = describe("role effective immediately on April 4", 0, 4, *ANCHORS)
    assert item["immediate"] and not dates and "filed" not in item["mentions"][0]
    with pytest.raises(DataQualityError):
        describe("role", -1, 3, *ANCHORS)


def test_cross_document_agreement_requires_same_office_and_explicit_date():
    targets = {k: [] for k in ROLES}
    own = {k: [] for k in ROLES}
    targets["cfo"] = [{}, {}, {}]
    own["cfo"] = [{ANCHORS[0]}, set(), {ANCHORS[1]}]
    matching = dict(own, cfo=[{ANCHORS[0]}], ceo=[{ANCHORS[1]}])
    a, b, c = attach(targets, own, [matching])["cfo"]
    assert a["common"] and not a["conflict"] and b["same_office"] and not b["both_dated"]
    assert not c["common"] and c["conflict"]
