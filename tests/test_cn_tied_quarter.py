"""The issuer-day retrieval can be replayed offline only with the complete captured ledger."""
from datetime import datetime, timezone, timedelta

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_tied_quarter as capture


def test_include_all_releases_without_intraday_precedence(monkeypatch):
    stamp = int(datetime(2016, 10, 27, tzinfo=timezone(timedelta(hours=8))).timestamp() * 1000)
    docs = [capture.A, capture.B, capture.C, capture.D, capture.LETTER, "extra"]
    data = [[capture.Q[0], p, "org", stamp, "x", None, "20161027" if i < 5 else "20161028", "dated"]
            for i, p in enumerate(docs)]
    monkeypatch.setattr(capture, "TITLES", capture.pin(data))
    monkeypatch.setattr(capture, "PRIOR", capture.pin(sorted(r[:5] for r in data[:4])))
    assert set(capture.scoped(data)) == set(docs[:-1])
    with pytest.raises(DataQualityError):
        capture.scoped(data[:-1])
    data[4][3] += 5000
    monkeypatch.setattr(capture, "TITLES", capture.pin(data))
    with pytest.raises(DataQualityError):
        capture.scoped(data)


def test_do_not_recover_an_unconfirmed_response_offline(tmp_path):
    with pytest.raises(DataQualityError):
        capture.verify(tmp_path)
    (tmp_path / "refused.json").write_text("{}", encoding="utf-8")
    with pytest.raises(DataQualityError):
        capture.verify(tmp_path, object())
    assert not (tmp_path / "ledger.json").exists()
