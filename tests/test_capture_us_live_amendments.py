"""A closed list of offline SEC documents with one committed response per request."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_us_live_amendments as capture


def request():
    key = "0000000001-26-000111"
    return dict(form="8-K/A", cik=1, accession=key, url=capture.document_url(1, key, "amend.htm"),
                filed="2026-12-07", header="a"*64, accepted="2026-12-07T14:00:00+00:00",
                observed="2026-12-07T14:16:00+00:00")


def test_capture_is_inert_without_fetch_flag(tmp_path, monkeypatch):
    monkeypatch.setattr(capture, "queue", lambda: [request()])
    monkeypatch.setattr(capture, "DEST", tmp_path)
    monkeypatch.setattr(capture, "acquire", lambda r: pytest.fail("network"))
    with pytest.raises(DataQualityError, match="Missing local"):
        capture.collect()
    assert not list(tmp_path.iterdir())


def test_missing_record_in_middle_or_partial_response_blocks_reuse(tmp_path):
    rows = [request(), dict(request(), cik=2)]
    assert capture.prefix(tmp_path, rows) == 0
    later = tmp_path / (capture.pin(rows[1]) + ".json.gz")
    later.touch()
    with pytest.raises(DataQualityError):
        capture.prefix(tmp_path, rows)
    (tmp_path / (capture.pin(rows[0]) + ".json.gz")).touch()
    assert capture.prefix(tmp_path, rows) == 2
    (tmp_path / "invalid.part").touch()
    with pytest.raises(DataQualityError):
        capture.prefix(tmp_path, rows)


def test_reject_unsafe_domain_path_timing_or_form():
    row = request()
    capture.validate(row)
    for bad in (dict(form="8-K"), dict(url=row["url"] + "?query"), dict(cik=2), dict(filed="2026-12-24"),
                dict(accepted="2026-12-07T14:20:00+00:00"), dict(url=row["url"].replace("amend", "../amend"))):
        with pytest.raises(DataQualityError):
            capture.validate(dict(row, **bad))


def test_original_bytes_and_actual_observation_required(tmp_path, monkeypatch):
    row = request()
    monkeypatch.setattr(capture, "inspect_raw", lambda url, data: data["body"])
    mock = dict(url=row["url"], body="original", observed_at="2026-12-26T10:00:00+00:00")
    args = (tmp_path, row, "SEC", capture.ENDPOINT)
    with pytest.raises(DataQualityError):
        capture.archive(*args, mock, "US", restricted=True)
    evidence = capture.archive(*args, mock, "US")
    body, meta = capture.stored(tmp_path, row)
    assert body == "original" and meta["evidence"] == evidence and meta["observed"] == mock["observed_at"]
    with pytest.raises(DataQualityError, match="present"):
        capture.archive(*args, mock, "US")
    other = tmp_path / "old"
    other.mkdir()
    capture.archive(other, *args[1:], dict(mock, observed_at=row["observed"]), "US")
    with pytest.raises(DataQualityError, match="Backdated"):
        capture.stored(other, row)
