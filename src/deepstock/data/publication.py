"""Bounded publication projections; native dataset manifests stay immutable."""
from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime
import hashlib
import json
import re

MAX_MANIFEST_CHARS = 100_000
MAX_BATCH_BYTES = 512 * 1024
MAX_BATCH_ITEMS = 500
PUBLISHED_FIELDS = frozenset({
    "id", "node", "market", "provider", "source_name", "source_sha256", "raw_sha256", "origin",
    "imported_at_utc", "rules", "contract", "preview_allowed", "status", "kind", "rows", "raw_rows",
    "quality", "data_start", "data_end", "clean_sha256",
})

GENERAL_CONTRACT_KEYS = frozenset({
    "market", "provider", "restricted", "adjustment", "price_adjustment", "total_return_adjustment",
    "retrieved_at_utc", "volume_unit", "amount_unit", "timezone", "license_note", "origin",
    "upstream_versions", "endpoint", "kind", "index_name", "padding", "unknown_policy",
    "reused_verified_price_only",
})


def valid_publication_contract(manifest: dict) -> bool:
    """Only explicitly reviewed capture contracts can carry QMT diagnostics."""
    c = manifest.get("contract", {})
    if not isinstance(c, dict):
        return False
    if c.keys() <= GENERAL_CONTRACT_KEYS:
        return True
    if manifest.get("provider") != "QMT" or manifest.get("market") != "CN":
        return False
    fixed = {"provider": "QMT", "market": "CN", "origin": "provider_response"}
    if any(c.get(k) != v for k, v in fixed.items()) or c.get("restricted") is not True:
        return False
    if c.get("strategy_input_approved") is not False:
        return False
    common = fixed.keys() | {"endpoint", "restricted", "strategy_input_approved", "request_sha256",
                             "code_commit", "retrieved_at_utc"}
    def digest(key, size):
        return isinstance(c.get(key), str) and bool(re.fullmatch(f"[0-9a-f]{{{size}}}", c[key]))

    if not digest("request_sha256", 64) or not digest("code_commit", 40):
        return False
    try:
        if datetime.fromisoformat(c["retrieved_at_utc"]).utcoffset() is None:
            return False
        if c.get("endpoint") in ("qmt_tick_snapshots", "qmt_subscribed_snapshots"):
            return c.keys() == common
        if c.get("endpoint") != "qmt_native_minutes":
            return False
        if "trade_date" in c and date.fromisoformat(c["trade_date"]).isoformat() != c["trade_date"]:
            return False
    except (TypeError, KeyError, ValueError):
        return False
    minute = {"normalizer": "qmt-native-minute-v1", "boundary": "left_closed_right_open",
              "volume_unit": "lots_100_shares", "amount_unit": "CNY", "adjustment": "none",
              "timezone": "Asia/Shanghai", "sdk_version": "250807.1.2"}
    if c.get("fill_data") is not False or any(c.get(k) != v for k, v in minute.items()):
        return False
    original = common | minute.keys() | {"fill_data"}
    # The original 41b9229 capture predates the separate normalizer and date pins.
    if c.keys() == original:
        return True
    expected = original | {"trade_date", "normalizer_code_commit"}
    if "minute_window" in c:
        if c["minute_window"] != "exact_0931_v1":
            return False
        expected.add("minute_window")
    return c.keys() == expected and digest("normalizer_code_commit", 40)


def canonical_json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')


def valid_upstream(value):
    if isinstance(value, list):
        return all(isinstance(item, str) and re.fullmatch('[0-9a-f]{64}', item) for item in value)
    return (isinstance(value, dict) and set(value) == {'representation', 'count', 'sha256'}
            and value['representation'] == 'sha256_v1'
            and type(value['count']) is int and value['count'] > 0
            and isinstance(value['sha256'], str) and bool(re.fullmatch('[0-9a-f]{64}', value['sha256'])))


def _sector_development_contract(manifest):
    """Keep the nested ETF research pins local and bind their digest to the public projection."""
    contract = manifest["contract"]
    fixed = {
        "endpoint": "sector_etf_development_v1", "market": "US", "provider": "Norgate",
        "origin": "derived_provider_export", "restricted": True, "timezone": "America/New_York",
        "volume_unit": "shares", "amount_unit": "USD", "padding": "NONE",
        "adjustment": "raw_NONE_and_TOTALRETURN",
    }
    sources = contract.get("sources")
    keys = {"benchmark_manifest", "distributions", "french_daily", "prior_counts_revision"}
    if (set(contract) != set(fixed) | {"distribution_provider", "policy", "sources"}
            or any(contract.get(k) != v for k, v in fixed.items())
            or contract["restricted"] is not True or contract["distribution_provider"] != "State Street"
            or any(manifest.get(k) != fixed[k] for k in ("provider", "origin", "market"))
            or manifest.get("node") != "quant-computer" or manifest.get("preview_allowed") is not False
            or not isinstance(sources, dict) or set(sources) != keys
            or not valid_upstream([contract["policy"], *(sources[k] for k in keys - {"prior_counts_revision"})])
            or not isinstance(sources["prior_counts_revision"], str)
            or not re.fullmatch("[0-9a-f]{40}", sources["prior_counts_revision"])):
        raise ValueError("Unrecognized restricted sector ETF provenance")
    digest = hashlib.sha256(canonical_json(contract)).hexdigest()
    return {**fixed, "license_note": "Restricted ETF research with State Street distributions. "
            "Local contract SHA-256 " + digest}


def publication_manifest(native):
    value = deepcopy(native)
    contract = value.get("contract")
    if (isinstance(contract, dict) and contract.get("endpoint") == "sector_etf_development_v1"
            and not contract.keys() <= GENERAL_CONTRACT_KEYS):
        value["contract"] = _sector_development_contract(value)
    for key in ('source_path', 'raw_file', 'clean_file'):
        value.pop(key, None)
    value['preview_allowed'] = False
    if len(json.dumps(value, allow_nan=False)) > MAX_MANIFEST_CHARS:
        upstream = value.get('contract', {}).get('upstream_versions')
        if not isinstance(upstream, list) or not upstream or not valid_upstream(upstream):
            raise ValueError('Oversized metadata has no valid upstream list to summarize')
        value['contract']['upstream_versions'] = {
            'representation': 'sha256_v1', 'count': len(upstream),
            'sha256': hashlib.sha256(canonical_json(upstream)).hexdigest(),
        }
    if len(json.dumps(value, allow_nan=False)) > MAX_MANIFEST_CHARS:
        raise ValueError('Metadata still exceeds the per-manifest publication limit')
    return value


def publication_batches(manifests):
    batch, size = [], 2  # JSON array brackets, plus commas below.
    for value in manifests:
        length = len(json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8'))
        if length + 2 > MAX_BATCH_BYTES:
            raise ValueError('Metadata exceeds the request publication limit')
        if batch and (len(batch) >= MAX_BATCH_ITEMS or size + 1 + length > MAX_BATCH_BYTES):
            yield batch
            batch, size = [], 2
        size += length + bool(batch)
        batch.append(value)
    if batch:
        yield batch
