"""Count SEC feed discoveries by accession while preserving repeated sightings and failures."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_us_feed_polls as feed


def test_reconcile_startup_and_daily_index():
    rows = [[10, "b", "ok", 100, 1, "sha", "source"]]
    observations = {("a", "feed"): ["b", "source"], ("a", "daily_index"): ["c", "index"],
                    ("b", "feed"): ["b", "source"], ("b", "daily_index"): ["a", "index"],
                    ("c", "daily_index"): ["c", "index"]}
    filings = {"a": ["8-K", "b"], "b": ["8-K", "a"], "c": ["8-K/A", "c"]}
    spans = {"a": [[0, 0]], "b": [[0, 0]]}
    results = feed.reconcile(observations, filings, spans, rows, [0])
    assert results["a"]["first"] == "feed"
    assert results["b"]["first"] == "daily_index" and results["c"]["runs"] == []
    rows[0][4] = 2
    with pytest.raises(DataQualityError, match="balance"):
        feed.reconcile(observations, filings, spans, rows, [0])


@pytest.mark.parametrize("issue", ["tie", "time", "body", "missing"])
def test_inconsistent_source(issue):
    row = [4, "a", "ok", 100, 1, "digest", "file"]
    channels = {("id", "feed"): ["a", "file"], ("id", "daily_index"): ["b", "later"]}
    files = {"id": ["8-K", "a"]}
    runs = {"id": [[0, 0]]}
    if issue == "tie":
        channels["id", "daily_index"][0] = "a"
    if issue == "time":
        files["id"][1] = "b"
    if issue == "body":
        row[-1] = "other"
    if issue == "missing":
        runs.clear()
    with pytest.raises(DataQualityError):
        feed.reconcile(channels, files, runs, [row], [0])


def sample(status, error, http=None):
    now = "2026-12-07T13:59:05.321321+00:00"
    row = dict(observed_at_utc=now, status=status, error=error, http_status=http, entries=0, unparsed_entries=0)
    value = dict(observed_at=now, http_status=http, url=feed.sec_edgar.CURRENT_FEED_URL, body=None, error=None)
    return row, value


@pytest.mark.parametrize("source,status", [("ReadTimeout", "timeout"), ("ConnectionError", "http_error")])
def test_failed_polls_have_no_entries(source, status):
    row, data = sample(status, source + " for current-8k-atom")
    data["error"] = source + ": example"
    assert feed.parse(row, data) == []
    data["body"] = "unexplained"
    with pytest.raises(DataQualityError):
        feed.parse(row, data)


def test_invalid_http_200_replayed_as_failure(monkeypatch):
    def malformed(body):
        raise feed.sec_edgar.StructureError("missing items")

    row, data = sample("invalid_structure", "missing items", 200)
    data["body"] = "<feed/>"
    monkeypatch.setattr(feed.sec_edgar, "parse_current_feed", malformed)
    assert feed.parse(row, data) == []
    with pytest.raises(DataQualityError):
        feed.parse(dict(row, status="ok"), data)


def test_duplicate_entries_do_not_imply_two_filings(monkeypatch):
    row, data = sample("ok", None, 200)
    data["body"] = "fixture"
    monkeypatch.setattr(feed.sec_edgar, "parse_current_feed",
                        lambda body: dict(entries=[{"accession": "same"}]*100, unparsed=0))
    assert len(feed.parse(dict(row, entries=100), data)) == 100
    with pytest.raises(DataQualityError):
        feed.parse(dict(row, entries=1), data)
