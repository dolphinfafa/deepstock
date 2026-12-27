from datetime import date, datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_observed_clocks as clocks

DEADLINE = datetime(2024, 7, 8, 13, tzinfo=timezone.utc)


@pytest.mark.parametrize("offset, expected", [(-1, "early"), (0, "equal"), (1, "later")])
def test_strict_arrival_including_subsecond_boundary(offset, expected):
    stamp = (DEADLINE + timedelta(microseconds=offset)).isoformat()
    assert clocks.status(stamp, DEADLINE) == expected
    assert clocks.status(stamp, DEADLINE, "2024-07-08T11:00:00Z") == expected


def test_zone_and_observation_checks():
    assert clocks.flag(None, None, DEADLINE) == [None, None, "missing"]
    for version, observed in [(None, DEADLINE.isoformat()), ("x", None), ("x", ""), ("x", "2024-07-08"),
                              ("x", "2024-07-08T09:00:00-04:00"), ("x", "2024-07-08T13:00:00")]:
        with pytest.raises(DataQualityError):
            clocks.flag(version, observed, DEADLINE)
    for accepted in (DEADLINE, DEADLINE + timedelta(hours=1)):
        with pytest.raises(DataQualityError):
            clocks.flag("x", DEADLINE.isoformat(), DEADLINE, accepted.isoformat())


def test_checks_retain_filing_day_restriction_and_utc_offsets():
    rows = clocks.checks()
    assert len(rows) == 200
    assert sum(r["joint"] for r in rows) == 38
    assert sum(r["paired"] for r in rows) == 4
    assert {clocks.utc(r["cutoff"]).hour for r in rows} == {13, 14}
    assert all(clocks.utc(r["cutoff"]).date() >= date(2024, 1, 1) for r in rows)


def test_missing_uses_and_repeated_receipts_are_distinct_concepts():
    stamp = DEADLINE.isoformat()
    one = clocks.flag("x", stamp, DEADLINE)
    two = clocks.flag("x", stamp, DEADLINE + timedelta(days=1))
    other = clocks.flag(None, None, DEADLINE)
    records = [{"prior": [one]}, {"prior": [two]}, {"prior": [other]}]
    assert clocks.summary(records, ["prior"])["prior"] == dict(
        uses=3, distinct=1, dates=["2024-07-08"], status=dict(equal=1, early=1, missing=1))
    records.append({"prior": [clocks.flag("x", "2026-12-26T00:00:00Z", DEADLINE)]})
    with pytest.raises(DataQualityError, match="Changing"):
        clocks.summary(records, ["prior"])


def test_unexpected_second_archive_or_duplicate_attachment_is_not_silent(tmp_path, monkeypatch):
    event = dict(accession="0000000000-24-000001", primary_document="one.htm", form="8-K",
                 acceptance_at="2024-07-08T10:00:00Z")
    with pytest.raises(DataQualityError, match="original"):
        clocks.attested(dict(event, form="8-K/A"), {}, DEADLINE)
    source = dict(version="doc", observed=DEADLINE.isoformat(), exhibit="one.htm")
    monkeypatch.setattr(clocks, "SOURCE", tmp_path)
    monkeypatch.setattr(clocks, "files", lambda *_: ("doc", {}))
    monkeypatch.setattr(clocks, "body", lambda *_: ("", "", source))
    entry = dict(primary=source, reports=[])
    p, choice, others = clocks.attested(event, entry, DEADLINE)
    assert p[0][-1] == "equal" and choice[0][-1] == "missing" and not others
    path = tmp_path / "documents" / "0000000000"
    path.mkdir(parents=True)
    (path / (event["accession"] + ".json.gz")).touch()
    with pytest.raises(DataQualityError, match="independently"):
        clocks.attested(event, entry, DEADLINE)
    monkeypatch.setattr(clocks, "files", lambda *_: ("doc", {"one.htm": "doc", "two.htm": "extra"}))
    page = dict(source=source, original=True, html_sha256=clocks.sha256(b"").hexdigest(),
                words_sha256=clocks.sha256(b"").hexdigest())
    with pytest.raises(DataQualityError, match="Duplicate"):
        clocks.attested(event, dict(entry, reports=[page, page]), DEADLINE)
