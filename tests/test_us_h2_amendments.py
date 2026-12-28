"""Local-only tests of fixed SEC amendment receipts. No live clients."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import capture_us_h2_amendments as capture


KEY = "0000000001-24-000003"
ROW = dict(cik=1, accession=KEY, primary="primary.htm", filed="2024-02-10", form="8-K/A",
           accepted="2024-02-10T15:00:00+00:00", url=capture.document_url(1, KEY, "primary.htm"))


@pytest.mark.parametrize("changes", [
    dict(form="8-K"), dict(cik=True), dict(accession="bad"), dict(primary="../x.htm"),
    dict(url="https://example.org/primary.htm"), dict(filed="2025-01-01"), dict(filed="2024-02-09"),
])
def test_scope(changes):
    with pytest.raises(DataQualityError):
        capture.validate(dict(ROW, **changes))


def test_pin_body_and_observation():
    raw = dict(url=ROW["url"], http_status=200, observed_at="2024-02-10T16:00:00+00:00", body="<html>ok</html>")
    msg = dict(endpoint=capture.NEW, request=ROW, provider="SEC", data=raw)
    html, receipt = capture.verify(capture.canonical(msg), ROW)
    assert html == raw["body"] and receipt["request"] == ROW
    for change in (dict(http_status=403), dict(body="<html>"), dict(observed_at=ROW["accepted"])):
        with pytest.raises(DataQualityError):
            capture.verify(capture.canonical(dict(msg, data=dict(raw, **change))), ROW)


def test_no_network_on_refusal_or_incomplete(tmp_path, monkeypatch):
    monkeypatch.setattr(capture, "DEST", tmp_path)
    monkeypatch.setattr(capture, "PLAN", capture.pin([ROW]))
    for filename in ("blocked.json", "pending.part", "unexpected.json.gz"):
        path = tmp_path / filename
        path.touch()
        with pytest.raises(DataQualityError):
            capture.gather([ROW])
        path.unlink()
