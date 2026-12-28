"""Scan development Form 4 purchase days against unadjusted high/low only."""
from collections import defaultdict
import csv
import gzip
import json
from hashlib import sha256

from deepstock.data.store import DataStore
from scripts.capture_h7_quarters import HISTORY, QUARTERS, ROOT, verify
from scripts.prepare_h7_count import preserve


def read(key, proof=None):
    data = gzip.decompress((ROOT / (key + ".json.gz")).read_bytes())
    if proof and sha256(data).hexdigest() != proof:
        raise ValueError("Different " + key)
    return json.loads(data)


def sources():
    intervals = read("intervals", "a95360f55dd686dbc66d3c804a75ec54220de1eca5035c8e13dd76c182bdc7a6")
    clocks = read("clocks", "b050b9deb9378ba726b6c2be85b02394536b51482bf028e0af2984c04b7c5f2a")
    forms = {}
    projection = sha256()
    for q in QUARTERS:
        proof = verify(q)
        rows = read(q)
        projection.update(sha256(json.dumps(rows, separators=(",", ":"), sort_keys=True).encode()).digest())
        for k, r in rows.items():
            if r["source"] != proof or forms.setdefault(k, r) != r:
                raise ValueError("Conflicting quarterly purchase")
    if projection.hexdigest() != "d60047a8922e67c696a8264e7d112aed296acb24119536346050103656e03dc2":
        raise ValueError("Quarterly inputs changed")
    return intervals, clocks, forms


def ranges():
    intervals, clocks, forms = sources()
    requests = defaultdict(set)
    missing = 0
    for key, r in forms.items():
        issuer = r["cik"]
        if issuer + ":" + key not in clocks:
            missing += 1
        for t, *_ in r["tx"]:
            for lo, hi, symbol in intervals[issuer]:
                if lo <= t <= hi:
                    requests[symbol].add(t)
    print("forms, missing clocks, symbols", len(forms), missing, len(requests), flush=True)
    store = DataStore()
    manifest = json.loads((HISTORY / "stock-inventory-20261207/manifest.json").read_bytes())
    if manifest["native_membership_capture_version"] != "009dbb8ca1591269a0d03e628442a92e261ebe1a1ee1fe1be0f85256a7482557":
        raise ValueError("Inventory membership mismatch")
    daily = {}
    for r in manifest["records"]:
        s = r["symbol"]
        if s not in requests or r["status"] != "ready":
            continue
        path = store.verified_path(store.get(r["version"]), "raw")
        with gzip.open(path, "rt", encoding="utf8") as f:
            days = {}
            for line in csv.DictReader(f):
                if line["date"] in requests[s] and line["date"] <= "2024-12-31":
                    if line["symbol"] != s or line["date"] in days:
                        raise ValueError("Bad inventory map")
                    days[line["date"]] = [float(line["low"]), float(line["high"])]
            daily[s] = days
    preserve("ranges", daily)


if __name__ == "__main__":
    ranges()
