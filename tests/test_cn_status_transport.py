"""A remote closed stream must terminate the delimiter loop. Never retry an API denial."""
from types import SimpleNamespace

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_status_history as reader


def test_partial_close_stops_the_loop():
    blocks = iter([b"hello", b""])
    sent = []
    guard = reader.CheckedSocket(SimpleNamespace(recv=lambda n: next(blocks), sendall=sent.append))
    assert guard.send(b"request") == 7 and sent == [b"request"]
    assert guard.recv(8192) == b"hello" and not guard.lost
    with pytest.raises(ConnectionError):
        guard.recv(8192)
    assert guard.lost


def test_loss_discards_partial_and_restarts_once(monkeypatch):
    delays, closures = [], []
    raw = SimpleNamespace(close=lambda: closures.append("closed"))
    context = SimpleNamespace(default_socket=reader.CheckedSocket(raw))

    def login():
        context.default_socket = raw
        return SimpleNamespace(error_code="0")

    def read(request):
        if not closures:
            context.default_socket.lost = True
            return "partial"
        return "complete"

    monkeypatch.setattr(reader.time, "sleep", delays.append)
    monkeypatch.setattr(reader, "fetcher", lambda _: read)
    result = reader.resilient(SimpleNamespace(login=login), context)({})
    assert result == "complete" and delays == [60] and closures == ["closed"]


def test_do_not_reconnect_on_provider_error(monkeypatch):
    def read(request):
        raise DataQualityError("denied")

    monkeypatch.setattr(reader, "fetcher", lambda _: read)
    monkeypatch.setattr(reader.time, "sleep", lambda *_: pytest.fail("unexpected retry"))
    context = SimpleNamespace(default_socket=reader.CheckedSocket(object()))
    with pytest.raises(DataQualityError, match="denied"):
        reader.resilient(None, context)({})
