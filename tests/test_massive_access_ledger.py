"""Rebuild the sanitized Massive REST audit without network or account access."""
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import re


LEDGER = Path(__file__).resolve().parents[1] / "docs/research/massive-access-20261225.csv"
RECEIPTS = {
    "acct01": (17, "e1f165ab099fb0f6f60cd042d45f327f82418059246655734fc8f74a78468d40"),
    "acct02": (26, "ea54ad0c82c61379ca746ec2174e254eee4472c39d6ddf5ca1cdbbc95f5eba1f"),
    "acct03": (25, "19a95ae3f31b6dd06797b27cc1a84631495169c6ceabcd2a1fd8219ea2622023"),
}


def test_massive_ledger_preserves_batch_receipts_and_response_counts():
    with LEDGER.open(encoding="ascii", newline="") as stream:
        records = list(csv.DictReader(stream))
    assert len({r["name"] for r in records}) == len(records) == 68
    assert Counter(r["http"] for r in records) == {"200": 51, "403": 17}
    batches = defaultdict(list)
    for row in records:
        batch = row.pop("batch")
        metadata = json.loads(row.pop("observations"))
        assert not metadata.keys() & row.keys()
        row.update(metadata)
        for field in ("http", "count", "params", "has_next"):
            row[field] = json.loads(row[field])
        assert re.fullmatch(r"/[A-Za-z0-9.:_/-]+", row["path"])
        assert not row["path"].startswith("//")
        assert all(not re.search("key|secret|token|auth", k, re.I) for k in row["params"])
        if row["http"] == 200:
            assert row["provider"] == "OK" and row["count"] > 0
        else:
            assert row["result"] == "access_denied" and row["count"] == 0
        batches[batch].append(json.dumps(row, sort_keys=True) + "\n")
    rebuilt = {k: (len(v), sha256("".join(v).encode("ascii")).hexdigest()) for k, v in batches.items()}
    assert rebuilt == RECEIPTS
