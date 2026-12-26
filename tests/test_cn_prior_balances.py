"""Synthetic restricted responses. Tests never connect to an external service."""
from decimal import Decimal
import gzip
from hashlib import sha256
import json

import pytest

from deepstock.data.store import DataQualityError, DataStore, write_json
from scripts import capture_cn_prior_balances as capture

CODE = "000001.SZ"
ROW = [CODE, "20190420", "20190423", "20180331", "4", 10.125, "1"]
EXTRAS = [11, None, 1.32, 1, 0.011]


def payload(rows=None, **changes):
    data = dict(fields=[*capture.BASE, *capture.EXTRA_FIELDS], items=rows if rows is not None else [ROW + EXTRAS])
    return json.dumps(dict(code=0, data=dict(data, **changes))).encode()


def test_fixed_contract_differs_from_base_and_type_one_keeps_implicit_request():
    first, extra = capture.request(CODE, "1"), capture.request(CODE, "4")
    assert "report_type" not in first.params and extra.params["report_type"] == "4"
    assert extra.params["end_date"] == "20201231" and first.params["start_date"] == "20100101"
    assert extra.key != capture.Request("income", extra.params).key
    for code, kind in [(CODE, "2"), ("SPY", "4"), ("000001", "1")]:
        with pytest.raises(DataQualityError):
            capture.request(code, kind)


@pytest.mark.parametrize("bad", [dict(has_more=True), dict(items=[ROW]), dict(fields=None),
                                  dict(items=[["000002.SZ", *ROW[1:], *EXTRAS]]),
                                  dict(items=[[*ROW, *EXTRAS[:-1], False]]),
                                  dict(items=[[*ROW, *EXTRAS[:-1], "10.5"]]),
                                  dict(items=[[*ROW, *EXTRAS[:-1], float("inf")]])])
def test_invalid_response_is_never_accepted(bad):
    with pytest.raises(DataQualityError):
        capture.parse(payload(**bad), CODE, "4", extended=True)


def test_precision_null_duplicate_multiplicity_and_reordered_columns():
    fields = [*capture.BASE, *capture.EXTRA_FIELDS]
    other = ROW + [4, *EXTRAS[1:]]
    rows = capture.parse(payload([(ROW + EXTRAS)[::-1], other[::-1]], fields=fields[::-1]), CODE, "4", extended=True)
    assert rows[0]["basic_eps"] == Decimal("0.011") and rows[0]["minority_gain"] is None
    assert rows[1]["n_income_attr_p"] == Decimal("10.125")
    assert capture.identity(rows) == {tuple(ROW): 2} and capture.identity(rows[:1]) != capture.identity(rows)
    with pytest.raises(DataQualityError):
        capture.parse(payload(), CODE, "5", extended=True)


def files(root, monkeypatch):
    monkeypatch.setattr(capture, "RESERVE", 1)
    folder = root / "base"
    req = capture.Request("income", capture.request(CODE, "4").params)
    data = payload([ROW], fields=capture.BASE)
    raw = folder / "native" / "income" / (req.key + ".json.gz")
    raw.parent.mkdir(parents=True)
    raw.write_bytes(gzip.compress(data))
    write_json(folder / "requests" / "income" / (req.key + ".json"),
               dict(request=req.body, version="parent", rows=1, raw_sha256=capture.digest(raw),
                    response_sha256=sha256(data).hexdigest()))
    return (root, DataStore(root), (None, (folder, {req.key: "parent"})), CODE, "4")


def test_probe_archives_are_non_previewable_and_offline_reproducible(tmp_path, monkeypatch):
    args = files(tmp_path, monkeypatch)
    saved = capture.checked(*args, lambda _: payload())
    assert capture.checked(*args) == saved
    ref = next((tmp_path / "requests").glob("*.json"))
    manifest = args[1].get(json.loads(ref.read_bytes())["version"])
    assert manifest["status"] == "evidence" and manifest["preview_allowed"] is False
    args[1].verified_path(manifest, "raw").write_bytes(b"changed")
    with pytest.raises(DataQualityError):
        capture.checked(*args)


def test_changed_base_bytes_block_even_a_valid_additional_response(tmp_path, monkeypatch):
    args = files(tmp_path, monkeypatch)
    next((tmp_path / "base" / "native" / "income").glob("*.gz")).write_bytes(gzip.compress(b"{}"))
    with pytest.raises(DataQualityError):
        capture.checked(*args, lambda _: pytest.fail("retried changed originals"))


@pytest.mark.parametrize("body", [payload([ROW + EXTRAS] * 2), b'{"code":-1,"msg":"private"}', b'broken'])
def test_changed_population_or_refusal_disables_retry_without_saving_provider_text(tmp_path, monkeypatch, body):
    args = files(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        capture.checked(*args, lambda _: body)
    marker = (tmp_path / "refused.json").read_bytes()
    assert b"private" not in marker and json.loads(marker)["body_sha256"] == sha256(body).hexdigest()
    assert not (tmp_path / "native").exists()
    with pytest.raises(DataQualityError):
        capture.checked(*args, lambda _: pytest.fail("retried refused probe"))
