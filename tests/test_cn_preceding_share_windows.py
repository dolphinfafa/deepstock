"""No unplanned period, duplicate request, or unconfirmed selection."""
import httpx
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_paired_share_lookups as prior
from scripts.cn_preceding_share_windows import ORIGINAL, acquire, limiter, params


def test_authorization_does_not_accept_the_previous_scope(tmp_path):
    with pytest.raises(DataQualityError):
        acquire(tmp_path, first=True, authorization=(ORIGINAL, ORIGINAL))


def test_local_attempt_record_before_request(monkeypatch, tmp_path):
    monkeypatch.setattr(prior, "SPACE", 0)
    assignment = ["601126", "demo", "20190101", "20191231"]
    allow = limiter(tmp_path, [assignment])
    for number in (41, 50):
        with pytest.raises(DataQualityError):
            allow(httpx.Request("POST", prior.API, data=params(*assignment, number)))
    assert not (tmp_path / "attempts").exists()
    req = httpx.Request("POST", prior.API, data=params(*assignment, 1))
    allow(req)
    with pytest.raises(FileExistsError):
        allow(req)
    assert len(list((tmp_path / "attempts").glob("*.json"))) == 1
