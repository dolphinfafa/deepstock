"""Retain only the labelled documents in each original SEC accession and guard the receipt prefix."""
import gzip

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_us_h2_exhibits as sec

KEY = ["0000000017", "0000000017-24-000007", "2024-02-22"]
ACCEPTED = "2024-02-21T23:01:27+00:00"


def select(name="ex99.htm", filed=KEY):
    docs = {name: {"status": "label"}, "other.htm": {"status": "unlabelled"}}
    record = dict(archive=17, filing=KEY, links={"documents": docs}, version="primary")
    clock = dict(filing=filed, accepted=ACCEPTED, primary="primary.htm")
    return sec.collect([record], [clock])


def fake(row, **edits):
    data = dict(http_status=200, url=row["url"], body="<html>991</html>", observed_at="2026-01-01T00:00:00Z")
    return sec.canonical(dict(provider="SEC", endpoint=sec.NEW, request=row, data=data | edits))


def test_select_binds_primary_filing_and_archive_and_disallows_unrelated_files():
    assert [r["url"].split("/")[-1] for r in select()] == ["ex99.htm"]
    for name in ("primary.htm", "ex99.pdf", "../ex99.htm"):
        with pytest.raises((ValueError, DataQualityError)):
            select(name)
    with pytest.raises(DataQualityError):
        select(filed=[*KEY[:2], "2024-02-23"])


def test_response_must_be_complete_and_observed_after_acceptance():
    row, = select()
    assert sec.verify(fake(row), row)[0] == "<html>991</html>"
    for edits in (dict(url="other"), dict(observed_at=ACCEPTED), dict(http_status=403),
                  dict(body="<html>no end"), dict(body="<html>Request Rate Threshold Exceeded</html>")):
        with pytest.raises(DataQualityError):
            sec.verify(fake(row, **edits), row)
    with pytest.raises(DataQualityError):
        sec.verify(fake(row), dict(row, primary="different"))


def test_read_only_and_non_prefix_cannot_fetch(tmp_path, monkeypatch):
    rows = select() + select("ex99b.htm")
    monkeypatch.setattr(sec, "DEST", tmp_path)
    monkeypatch.setattr(sec, "PLAN", sec.pin(rows))
    monkeypatch.setattr(sec, "fetch_one", lambda *_: pytest.fail("No network allowed"))
    with pytest.raises(DataQualityError):
        sec.gather(rows)
    sec.path(rows[1]).write_bytes(gzip.compress(fake(rows[1])))
    with pytest.raises(DataQualityError):
        sec.gather(rows, fetch=True)
    sec.path(rows[0]).write_bytes(gzip.compress(fake(rows[0])))
    with pytest.raises(DataQualityError):
        sec.gather(rows)
    sec.path(rows[1]).write_bytes(gzip.compress(fake(rows[1], observed_at="2026-01-01T00:00:02Z")))
    current, size = sec.gather(rows)
    assert len(current) == 2 and size == 2 * len("<html>991</html>")
