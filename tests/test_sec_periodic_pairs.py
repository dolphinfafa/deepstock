"""Period pairing, capture integrity and offline failures. No SEC requests."""
from datetime import date, datetime, timedelta
import json
from types import SimpleNamespace

import pytest

from deepstock.data.store import DataQualityError, DataStore, write_json
from scripts import capture_sec_periodic_pairs as pairs


def filing(period="2024-03-31", **changes):
    when = str(date.fromisoformat(period) + timedelta(days=32))
    return dict(dict(cik=17, form="10-Q", accepted=when + "T18:00:00+00:00", filed=when,
                     period=period, accession=period, url="https://www.sec.gov/" + period), **changes)


def test_exact_clock_issuer_form_end_and_ambiguity():
    current = filing()
    def before(n, **kw):
        return filing(str(date.fromisoformat(current["period"]) - timedelta(days=n)), **kw)
    matches = [before(380), before(350)]
    wrong = [before(381), before(349), before(364, form="10-Q/A"), before(364, cik=18),
             before(364, filed=current["filed"]), before(364, accepted=current["accepted"]),
             before(364, form="10-K")]
    assert pairs.earlier(current, wrong + matches[::-1]) == matches
    rows = [dict(current=None, candidates=[]), dict(current=current, candidates=matches)]
    assert list(pairs.documents(rows)) == [current["url"]]
    rows.append(dict(current=current, candidates=matches[:1]))
    assert len(pairs.documents(rows)) == 2
    assert pairs.describe(rows, "u")["counts"]["no_current"] == 1


def test_access_errors_and_truncation(monkeypatch):
    url = "https://www.sec.gov/test"
    data = dict(url=url, http_status=200, body="<HTML>Q</html>", observed_at="2026-12-26T20:00:00+00:00")
    for changes in (dict(url="other"), dict(http_status=403), dict(body="<html>abc"),
                    dict(body="<html>Request Rate Threshold Exceeded</html>"), dict(observed_at="2020-01-01")):
        with pytest.raises(DataQualityError):
            pairs.inspect_raw(url, {**data, **changes})
    monkeypatch.setattr(pairs, "MAX_BODY_BYTES", len(data["body"]))
    with pytest.raises(DataQualityError):
        pairs.inspect_raw(url, data)


def test_cache_cannot_cross_urls_or_change(tmp_path, monkeypatch):
    row = filing()
    store = DataStore(tmp_path)
    stamp = "2026-12-26T20:00:00+00:00"
    raw = dict(url=row["url"], body="<html>q</html>", observed_at=stamp, http_status=200)
    path = tmp_path / "q.json"
    write_json(path, raw)
    m = store.import_file(path, dict(market="US", provider="SEC", endpoint=pairs.ENDPOINT, origin="provider_response"))
    reply = SimpleNamespace(**{**raw, "observed_at": datetime.fromisoformat(stamp)},
                            redirects=[], capture_version=m["id"])
    monkeypatch.setattr(pairs.shutil, "disk_usage", lambda *_: SimpleNamespace(free=15 * 2**30))
    with pytest.raises(DataQualityError, match="offline"):
        pairs.receipt(tmp_path, store, row)
    client = SimpleNamespace(get=lambda *args: reply)
    result = pairs.receipt(tmp_path, store, row, client)
    assert result == pairs.receipt(tmp_path, store, row)
    with pytest.raises(DataQualityError):
        pairs.verified(store, "other", m["id"])
    path = next((tmp_path / "receipts").glob("*.json"))
    write_json(path, {**json.loads(path.read_bytes()), "observed_at": "different"})
    with pytest.raises(DataQualityError):
        pairs.receipt(tmp_path, store, row)
