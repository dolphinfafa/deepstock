"""News windows preserve original uses and publish times without any real account access."""
from datetime import datetime, timezone
import json

import httpx
import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_us_h2_news as news


def filing(n, day, symbols):
    return dict(filing=["0000000001", str(n), day], symbols=symbols)


def article(moment="2024-01-02T03:00:00Z"):
    return dict(id="t", published_utc=moment, tickers=["AAA"])


def request():
    return news.plans([filing(1, "2024-01-02", ["AAA"])])[0]


def test_overlapping_uses_keep_their_indices_and_never_fill_an_unrequested_gap():
    rows = [filing(1, "2024-01-02", ["AAA", "A.B"]), filing(2, "2024-01-05", ["AAA"]),
            filing(3, "2024-01-14", ["AAA"]), filing(4, "2024-04-14", [])]
    q = news.plans(rows)
    assert len(q) == 3 and [r["uses"] for r in q] == [[0], [0, 1], [2]]
    a, b = [r["params"] for r in q if r["params"]["ticker"] == "AAA"]
    assert a[news.START] == "2023-12-26T05:00:00Z" and a[news.END] == b[news.START]
    assert not news.overlap(a, b)
    with pytest.raises(DataQualityError):
        news.plans([filing(1, "2024-01-05", ["AAA", "AAA"])])


def decode(results, **changes):
    data = dict(status="OK", results=results)
    return news.unpack(json.dumps(data | changes).encode(), datetime.now(timezone.utc).isoformat(), request())


def test_validate_order_boundary_time_ticker_and_completeness():
    early = article("2023-12-26T05:00:00Z")
    assert decode([early, article()])["results"][0] == early
    for rows in ([article(), early], [article("2024-01-04T05:00:00Z")], [dict(article(), tickers=["BBB"])],
                 [article()] * 1000, [article("2023-12-26T04:59:59Z")]):
        with pytest.raises(DataQualityError):
            decode(rows)
    for changes in (dict(count=2), dict(next_url="next"), dict(status="DELAYED")):
        with pytest.raises(DataQualityError):
            decode([article()], **changes)


def test_auth_stays_in_header_and_bad_response_cannot_be_retried_or_archived(tmp_path, monkeypatch):
    token = "synthetic_test_only"
    monkeypatch.setattr(news, "load_env_value", lambda *_: token)
    hits = []

    def handler(req):
        assert token not in str(req.url) and req.headers["authorization"] == "Bearer " + token
        hits.append(req.url.path)
        return httpx.Response(200, json=dict(status="OK", results=[], echo=token))

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        for _ in range(2):
            with pytest.raises(DataQualityError):
                news.acquire(client, request(), tmp_path, tmp_path, 2000)
    assert hits == [news.PATH] and token not in (tmp_path / "blocked.json").read_text()
    assert not news.entry(tmp_path, request()).exists() and not (tmp_path / "review").exists()


def test_round_trip_original_and_exclusive_creation(tmp_path, monkeypatch):
    monkeypatch.setattr(news, "load_env_value", lambda *_: "synthetic_test_only")
    handler = httpx.MockTransport(lambda _: httpx.Response(200, json={"status": "OK", "results": [article()]}))
    with httpx.Client(transport=handler) as client:
        news.acquire(client, request(), tmp_path, tmp_path, 2000)
        assert news.open_record(tmp_path, request())[0]["results"] == [article()]
        with pytest.raises(DataQualityError):
            news.acquire(client, request(), tmp_path, tmp_path, 2000)
