"""Exact identities and offline replay for five-minute control requests."""
from copy import deepcopy
from datetime import date
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts.capture_cn_turnover_intraday import (
    CLIENT, DAYS, FIELDS, STAMPS, complete, fen, one, read_batch, request, selected, sequence, validate,
)


def reply(req):
    d = req["start_date"]
    return dict(status="0", columns=list(FIELDS), sdk_sha256=CLIENT, request=deepcopy(req),
                received_at="2026-12-27T00:00:00+00:00",
                rows=[[d, d.replace("-", "") + t + "00000", req["code"], "15.0200", "100"] for t in STAMPS])


def fixtures():
    return [[d, "both", f"{600000 + n:06d}.SH", f"{601000 + n:06d}.SH"] for d, count in DAYS.items()
            for n in range(count)]


def test_first_pair_per_date():
    chosen = fixtures()
    first, all_keys = sequence(chosen, True), sequence(chosen, False)
    assert first == all_keys[:6] and len(all_keys) == len(set(all_keys)) == 46
    assert [d for d, _ in first[::2]] == list(DAYS)
    with pytest.raises(DataQualityError):
        selected(chosen)
    chosen[0][3] = chosen[0][2]
    with pytest.raises(DataQualityError):
        sequence(chosen, True)


def test_only_fixed_sessions():
    day = "20201023"
    req = request(day, "600000.SH")
    assert req["start_date"] == req["end_date"] == date.fromisoformat(day).isoformat()
    assert req["frequency"] == "5" and req["adjustflag"] == "3"
    assert req["code"] == "sh.600000" and req["fields"] == "date,time,code,close,volume"
    with pytest.raises(DataQualityError):
        request("20210101", "600000.SH")


@pytest.mark.parametrize("value", ["0", "-1", "1.0001", "NaN", "1e3", 1.2])
def test_bad_price(value):
    with pytest.raises(DataQualityError):
        fen(value)


def test_partial_is_different_from_zero_and_blank():
    key = ("20201023", "600000.SH")
    sample = reply(request(*key))
    assert complete(validate(sample, *key))
    sample["rows"][0][-1] = "0"
    assert validate(sample, *key)["0935"] == [1502, 0]
    assert complete(validate(sample, *key))
    sample["rows"][0][-2:] = ["", None]
    assert validate(sample, *key)["0935"] == [None, None]
    assert not complete(validate(sample, *key))
    sample["rows"] = sample["rows"][1:]
    assert "0935" not in validate(sample, *key) and not complete(validate(sample, *key))
    sample["rows"].clear()
    assert validate(sample, *key) == {}


@pytest.mark.parametrize(("field", "value"), [
    (0, "2020-10-22"), (1, "20201022093500000"), (1, "20201023113000000"),
    (1, "20201023093000000"), (2, "sh.600001"), (4, "1.5"),
])
def test_record_validation(field, value):
    key = ("20201023", "600000.SH")
    sample = reply(request(*key))
    sample["rows"][0][field] = value
    with pytest.raises(DataQualityError):
        validate(sample, *key)


def test_no_fetch_without_probe_or_after_completion(tmp_path, monkeypatch):
    monkeypatch.setattr("scripts.capture_cn_turnover_intraday.shutil.disk_usage", lambda _: type("Disk", (), {"free": 2**36}))
    calls = []

    def fetch(req):
        calls.append(req)
        return reply(req)

    pairs = fixtures()
    with pytest.raises(DataQualityError):
        read_batch(tmp_path, pairs, fetch=fetch)
    assert not calls
    _, probe = read_batch(tmp_path, pairs, probe=True, fetch=fetch)
    assert len(calls) == probe["complete"] == 6
    original, stamp = read_batch(tmp_path, pairs, fetch=fetch)
    assert len(calls) == stamp["complete"] == 46 and stamp["intervals"] == 46 * 48
    assert read_batch(tmp_path, pairs, fetch=fetch) == (original, stamp)
    assert len(calls) == 46
    path = tmp_path / "full.json"
    bad = json.loads(path.read_bytes())
    bad["responses"].clear()
    path.write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(DataQualityError):
        read_batch(tmp_path, pairs, fetch=fetch)
    assert len(calls) == 46


def test_error_receipt_and_no_unchecked_save(tmp_path, monkeypatch):
    monkeypatch.setattr("scripts.capture_cn_turnover_intraday.shutil.disk_usage", lambda _: type("Disk", (), {"free": 2**36}))
    with pytest.raises(DataQualityError):
        one(tmp_path, "20201023", "600000.SH", fetch=lambda req: dict(reply(req), status="denied"))
    assert not (tmp_path / "native").exists() and (tmp_path / "stopped.json").exists()
