"""Bounded publication of a committed synthetic ADX capture, independent of the earlier inventory."""
from contextlib import closing
import gzip
import hashlib
import json
from types import SimpleNamespace

import pytest

from deepstock.adx_shadow import bundle, open_state
from deepstock.data.store import DataStore, digest, write_json
from scripts import publish_data_catalog as catalog
from scripts import run_adx_shadow as cli


def setup_capture(tmp_path, monkeypatch, *, mismatch=False):
    store = DataStore(tmp_path, node="quant-computer")
    root = tmp_path / "artifacts/research/adx-shadow-v1"
    folder = root / "captures/20240104T002343000000Z"
    day = "2024-01-03"
    shared = {"provider": "Norgate", "restricted": True, "market": "US"}
    versions = []
    for i in (1, 2):
        path = tmp_path / f"response-{i}.json"
        write_json(path, {"local": "private provider data"})
        meta = {**shared, "origin": "provider_response", "endpoint": "adx-quote-life"}
        versions.append(store.import_file(path, meta)["id"])
    folder.mkdir(parents=True)
    export = folder / "prices.csv.gz"
    with gzip.open(export, "wt", encoding="utf-8") as out:
        out.write(f"date,symbol,adjusted_close\n{day},SPY,123.45\n")
    meta = {**shared, "origin": "derived_provider_export", "timezone": "America/New_York",
            "padding": "NONE", "upstream_versions": versions}
    combined = store.import_file(export, meta)["id"]
    capture = {"day": day, "versions": versions[::-1] if mismatch else versions, "combined_version": combined,
               "failures": [], "records": [{"private": "local identity"}]}
    write_json(folder / "capture.json", capture)
    write_json(root / "captures/20240105T000000000000Z/capture.json", {"failures": ["other attempt"]})
    key = hashlib.sha256(json.dumps(capture, sort_keys=True).encode()).hexdigest()
    with closing(open_state(root / "state.sqlite3")) as db:
        with db:
            db.execute("INSERT INTO plans VALUES (?, 1, ?)", (day, json.dumps({"input_hash": key})))
        value = bundle(db, day, key)
    write_json(root / "latest.json", value)
    settings = SimpleNamespace(project_root=tmp_path, public_base_url="https://test.invalid", node_token="test")
    monkeypatch.setattr(cli, "settings", settings)
    monkeypatch.setattr(catalog, "settings", settings)
    monkeypatch.setattr(cli, "capture", lambda *args: pytest.fail("unnecessary SDK call"))
    monkeypatch.setattr(cli, "open_state", lambda *args: pytest.fail("ledger reopened for writing"))
    monkeypatch.setattr(catalog.httpx, "post", lambda *a, **kw: pytest.fail("unexpected HTTP request"))
    monkeypatch.setattr(DataStore, "manifests", lambda *a: pytest.fail("unnecessary full inventory scan"))
    return root, value, store, [*versions, combined]


def test_recorded_plan_publishes_only_exact_versions_and_retry_sends_nothing(tmp_path, monkeypatch):
    root, value, _, keys = setup_capture(tmp_path, monkeypatch)
    before = {p: digest(p) for p in root.rglob("*") if p.is_file()}
    sent = []

    def post(url, **kw):
        body = kw["json"]
        sent.append((url.split("/")[-1], body))
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"published": len(body)})

    monkeypatch.setattr(catalog.httpx, "post", post)
    cli.publish_observation(root, value)
    assert [p[0] for p in sent] == ["adx-shadow", "data-versions"]
    assert sent[0][1] == value
    rows = sent[1][1]
    assert [r["id"] for r in rows] == keys
    assert all(r["preview_allowed"] is False for r in rows)
    assert all(set(r).isdisjoint({"source_path", "raw_file", "clean_file"}) for r in rows)
    assert rows[-1]["contract"]["upstream_versions"] == keys[:-1]
    assert not any(s in json.dumps(rows) for s in ["123.45", "private provider data", "local identity"])
    assert cli.run(SimpleNamespace(catalog_only=True), root) == 0
    assert len(sent) == 2
    assert cli.run(SimpleNamespace(publish_only=True), root) == 0
    assert sent[-1] == ("adx-shadow", value) and len(sent) == 3
    assert before == {p: digest(p) for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize("damage", ["plan", "date", "order", "file", "raw", "identity", "unrecorded", "extra"])
def test_scoped_publisher_refuses_unverified_capture_before_http(tmp_path, monkeypatch, damage):
    root, value, store, keys = setup_capture(tmp_path, monkeypatch, mismatch=damage == "order")
    if damage == "plan":
        value["input_hash"] = "f" * 64
    elif damage == "date":
        value["data_date"] = "2024-01-02"
    elif damage == "file":
        next(root.glob("captures/*/prices.csv.gz")).write_bytes(b"changed")
    elif damage == "raw":
        store.verified_path(store.get(keys[1]), "raw").write_bytes(b"changed")
    elif damage in ("identity", "extra"):
        native = store.get(keys[1])
        if damage == "identity":
            native["contract"]["endpoint"] = "adx-other"
        else:
            native["unreviewed"] = ["private provider data"]
        write_json(store.root / keys[1] / "manifest.json", native)
    elif damage == "unrecorded":
        value["status"] = "input_blocked"
    with pytest.raises(ValueError):
        cli.publish_catalog(root, value)


def test_failed_metadata_delivery_does_not_replay_observation_or_change_ledger(tmp_path, monkeypatch):
    root, value, _, keys = setup_capture(tmp_path, monkeypatch)
    before = digest(root / "state.sqlite3")
    reports = []
    monkeypatch.setattr(cli, "publish", reports.append)
    monkeypatch.setattr(catalog.httpx, "post", lambda *a, **kw: SimpleNamespace(
        raise_for_status=lambda: None, json=lambda: {"published": 0}))
    with pytest.raises(RuntimeError, match="acknowledgement"):
        cli.publish_observation(root, value)
    monkeypatch.setattr(catalog.httpx, "post", lambda *a, **kw: SimpleNamespace(
        raise_for_status=lambda: None, json=lambda: {"published": len(kw["json"])}))
    assert cli.publish_catalog(root, value) == {"published": len(keys), "already_acknowledged": 0}
    assert reports == [value] and digest(root / "state.sqlite3") == before
