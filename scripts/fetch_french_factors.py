"""Download and pin Kenneth French daily factors (owner-approved free academic source).

Writes the original archives and a parsed, combined daily table (decimals) to
``artifacts/research/factors/french-<UTC stamp>/`` with SHA-256 digests. Every
study records the folder it used. Only the two fixed Dartmouth URLs are read.

    python -m scripts.fetch_french_factors
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json

import httpx

from deepstock.data.store import ROOT
from deepstock.research import factors

URLS = {"five_factor_daily": factors.FIVE_FACTOR_DAILY, "momentum_daily": factors.MOMENTUM_DAILY}


def main(argv=None, http: httpx.Client | None = None) -> int:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "artifacts/research/factors" / f"french-{stamp}"
    out.mkdir(parents=True, exist_ok=False)
    client = http or httpx.Client(timeout=60.0, follow_redirects=False)
    manifest, tables = {"retrieved_at_utc": stamp, "files": {}}, {}
    for key, url in URLS.items():
        response = client.get(url, headers={"User-Agent": "deepstock-research"})
        response.raise_for_status()
        payload = response.content
        (out / f"{key}.zip").write_bytes(payload)
        manifest["files"][key] = {"url": url, "sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload)}
        tables[key] = factors.parse_french_daily(factors.read_zip_csv(payload))
    combined = factors.combine(tables["five_factor_daily"], tables["momentum_daily"])
    combined.to_csv(out / "factors_daily.csv", index_label="date")
    manifest.update(rows=int(len(combined)), first=str(combined.index.min().date()), last=str(combined.index.max().date()),
                    columns=list(combined.columns), units="decimal daily returns")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"folder": str(out), **{k: v for k, v in manifest.items() if k != "files"}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
