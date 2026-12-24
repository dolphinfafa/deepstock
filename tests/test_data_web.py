import pandas as pd
import pytest
from test_web_platform import client, initialized_database, _login
from deepstock.data import DataStore
from deepstock.web.database import SessionLocal
from deepstock.web.data_catalog import register_manifest


def test_data_authentication_and_limit_guards(client):
    assert client.get("/api/data").status_code == 401
    assert client.get("/api/data-audits").status_code == 401
    headers, _ = _login(client)
    assert client.get("/api/data?limit=101", headers=headers).status_code == 422
    assert client.get("/api/data/not-a-version/preview", headers=headers).status_code == 404
    result = client.get("/api/data", headers=headers)
    assert result.status_code == 200 and "items" in result.json()
    assert "reports" in client.get("/api/data-audits", headers=headers).json()


def test_preview_versions_raw_flags_and_no_arbitrary_paths(client, tmp_path, monkeypatch):
    source = tmp_path / "preview.csv"
    pd.DataFrame([dict(date="20240102", symbol="spy", adjusted_close=100)]).to_csv(source, index=False)
    store = DataStore(tmp_path, node="deepstock-server")
    m = store.import_file(source, {"market": "US", "provider": "test fixture"})
    with SessionLocal() as s:
        register_manifest(s, m)
        s.commit()
    monkeypatch.setattr("deepstock.web.app.DataStore", lambda root: store)
    headers, _ = _login(client)
    for layer in ["raw", "clean"]:
        response = client.get(f"/api/data/{m['id']}/preview?layer={layer}&limit=1", headers=headers)
        assert response.status_code == 200 and len(response.json()["rows"]) == 1
    clean = client.get(f"/api/data/{m['id']}/preview", headers=headers).json()
    assert "_raw_row" in clean["columns"] and "_quality_flags" in clean["columns"]
    assert client.get(f"/api/data/{m['id']}/preview?layer=../../etc", headers=headers).status_code == 422
    source.write_text("new source, old snapshot still intact")
    assert client.get(f"/api/data/{m['id']}/preview?layer=raw", headers=headers).status_code == 200


def test_licensed_node_metadata_cannot_preview_or_publish_rows(client):
    body = {"id": "a" * 64, "node": "quant-computer", "market": "US", "provider": "Norgate Data", "source_name": "licensed.csv",
            "preview_allowed": False, "status": "ready", "rows": 1, "quality": {"issues": []}}
    assert client.post("/api/agent/research/data-versions", json=[body]).status_code == 401
    headers = {"Authorization": "Bearer test-node-token"}
    assert client.post("/api/agent/research/data-versions", headers=headers, json=[body]).status_code == 200
    assert client.post("/api/agent/research/data-versions", headers=headers, json=[{**body, "rows_data": [[1, 2]]}]).status_code == 422
    auth, _ = _login(client)
    response = client.get(f"/api/data/{body['id']}/preview", headers=auth)
    assert response.status_code == 200 and response.json()["rows"] == []


def test_qmt_diagnostic_contracts_are_price_free_immutable_and_endpoint_specific(client):
    endpoint = "/api/agent/research/data-versions"
    headers = {"Authorization": "Bearer test-node-token"}
    common = {"provider": "QMT", "market": "CN", "origin": "provider_response", "restricted": True,
              "request_sha256": "c" * 64, "code_commit": "b" * 40, "strategy_input_approved": False,
              "retrieved_at_utc": "2026-11-05T05:09:04+00:00"}
    minute = {**common, "endpoint": "qmt_native_minutes", "normalizer": "qmt-native-minute-v1",
              "boundary": "left_closed_right_open", "volume_unit": "lots_100_shares", "amount_unit": "CNY",
              "adjustment": "none", "fill_data": False, "timezone": "Asia/Shanghai", "sdk_version": "250807.1.2",
              "normalizer_code_commit": "d" * 40, "trade_date": "2026-09-23"}
    base = {"node": "quant-computer", "market": "CN", "provider": "QMT", "source_name": "synthetic.csv",
            "preview_allowed": False, "status": "ready", "quality": {"issues": []}}
    original = {k: v for k, v in minute.items() if k not in {"normalizer_code_commit", "trade_date"}}
    contracts = [minute, {**minute, "minute_window": "exact_0931_v1"}, original,
                 {**common, "endpoint": "qmt_tick_snapshots"}, {**common, "endpoint": "qmt_subscribed_snapshots"}]
    items = [{**base, "id": str(i) * 64, "contract": c} for i, c in enumerate(contracts, 1)]
    for _ in range(2):
        assert client.post(endpoint, headers=headers, json=items).json() == {"published": 5}
    for update in ({"trade_date": "2026-09-23"}, {"normalizer_code_commit": "d" * 40},
                   {"minute_window": "exact_0931_v1"}):
        item = {**base, "id": "e" * 64, "contract": {**original, **update}}
        assert client.post(endpoint, headers=headers, json=[item]).status_code == 422
    for update in ({"minute_window": [[5]]}, {"request_sha256": "private"}, {"code_commit": ["1" * 40]},
                   {"trade_date": "2026-02-31"}, {"fill_data": 0}, {"strategy_input_approved": True},
                   {"endpoint": "qmt_tick_snapshots"}, {"sdk_version": {"raw": []}}, {"bars": []},
                   {"retrieved_at_utc": "2026-11-05"}, {"normalizer_code_commit": None}, {"restricted": False}):
        item = {**base, "id": "e" * 64, "contract": {**minute, **update}}
        assert client.post(endpoint, headers=headers, json=[item]).status_code == 422
    wrong = {**items[0], "id": "e" * 64, "provider": "other"}
    assert client.post(endpoint, headers=headers, json=[wrong]).status_code == 422
    changed = {**items[0], "contract": {**minute, "trade_date": "2026-09-24"}}
    assert client.post(endpoint, headers=headers, json=[changed]).status_code == 422


def test_all_strategy_annualized_slots_and_cohorts_never_fake_cagr(client):
    headers, _ = _login(client)
    result = client.get("/api/strategies", headers=headers).json()
    rows = result["strategies"] if isinstance(result, dict) else result
    for row in rows:
        assert "annualization" in row
    archived = client.get("/api/strategies?archived=true", headers=headers).json()
    auction = next(r for r in archived if r["id"] == "csi300_opening_auction")
    assert auction["annualization"]["value"] is None
    tail = next(r for r in rows if r["id"] == "cn_etf_tail_momentum")
    assert tail["annualization"]["value"] is None


def test_native_member_contract_accepts_bounded_policy_not_raw_payload(client):
    body = {"id": "d" * 64, "node": "quant-computer", "market": "US", "provider": "Norgate",
            "source_name": "synthetic-member-policy.csv", "preview_allowed": False, "status": "ready", "rows": 1,
            "quality": {"issues": []}, "contract": {"kind": "historical_membership_daily", "index_name": "S&P 500 Current & Past",
                "padding": "NONE", "unknown_policy": "No inferred membership", "reused_verified_price_only": False}}
    headers = {"Authorization": "Bearer test-node-token"}
    assert client.post("/api/agent/research/data-versions", headers=headers, json=[body]).status_code == 200
    invalid = {**body, "id": "e" * 64, "contract": {**body["contract"], "native_rows": [{"price": 123}]}}
    assert client.post("/api/agent/research/data-versions", headers=headers, json=[invalid]).status_code == 422
    auth, _ = _login(client)
    assert client.get(f"/api/data/{body['id']}/preview", headers=auth).json()["rows"] == []


def test_upstream_digest_is_bounded_validated_and_immutable(client):
    import hashlib
    from deepstock.data.publication import publication_manifest
    native = {'id': 'f' * 64, 'node': 'quant-computer', 'market': 'US', 'provider': 'Norgate',
              'source_name': 'synthetic.csv', 'preview_allowed': False, 'status': 'ready',
              'contract': {'upstream_versions': [hashlib.sha256(str(i).encode()).hexdigest() for i in range(2701)]}}
    headers = {'Authorization': 'Bearer test-node-token'}
    assert client.post('/api/agent/research/data-versions', headers=headers, json=[native]).status_code == 422
    wire = publication_manifest(native)
    for _ in range(2):
        assert client.post('/api/agent/research/data-versions', headers=headers, json=[wire]).json() == {'published': 1}
    changed = publication_manifest({**native, 'contract': {'upstream_versions': native['contract']['upstream_versions'][::-1]}})
    assert client.post('/api/agent/research/data-versions', headers=headers, json=[changed]).status_code == 422
    for invalid in ({'representation': 'sha256_v1', 'count': True, 'sha256': 'a' * 64},
                    {'representation': 'sha256_v1', 'count': 2701, 'sha256': 'invalid'},
                    {'representation': 'sha256_v1', 'count': 2701, 'sha256': 'a' * 64, 'rows': [123]},
                    [{'price': 123}], 'a' * 64):
        value = {**wire, 'id': '0' * 64, 'contract': {'upstream_versions': invalid}}
        assert client.post('/api/agent/research/data-versions', headers=headers, json=[value]).status_code == 422
