"""Check the two public-document inventories before pairing them with any issuer release."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime

from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_interim_comparisons import check_entry, naming
from scripts.report_cn_prior_readings import expanded
from scripts.report_cn_statement_evidence import require


def merge(root, proofs, entries, versions, supplemental):
    records = {}
    for host in ("server", "quantitative"):
        key, selection, ledger = proofs[host]
        data = open_register(root / "readings", key)
        require(data["host"] == host and data["versions"] == VERSIONS and data["source"] == selection
                and pin(data["ledger"]) == ledger and data["ledger"].keys() == data["records"].keys()
                and not records.keys() & data["records"].keys(), "Changed collection host or receipt")
        contents = expanded(data) if supplemental else data["records"]
        claimed = {}
        for path, reading in contents.items():
            period, r = entries[path]
            sha, received, size = data["ledger"][path]
            require(sha == reading["source"] and (len(sha) == 64 and size > 0)
                    and datetime.fromisoformat(received).tzinfo is not None, "Missing receipt or file identity")
            require(reading["period"] == period and reading["code"] == r[0] and path == r[1],
                    "Different issuer or period")
            require((host == "server") == (path in versions) and versions.get(path, sha) == sha,
                    "File on different host or different version")
            claimed[path] = [period, r[0], r[4]]
        require(pin(claimed) == selection, "Mismatched archive descriptions")
        records.update(contents)
    require(records.keys() == entries.keys(), "Incomplete originals")
    return records


def identities(entries, records, exceptions=(), additional=()):
    """No identity chaining. An unmarked, independently identified older issue can support a later cover."""
    anchors = defaultdict(list)
    publications = defaultdict(lambda: defaultdict(list))
    identity = {}
    for p, (period, item) in sorted(entries.items()):
        row = records[p]
        code = item[0]
        day = check_entry(item[:4], code)
        require(period < day and row["period"] == period and row["code"] == code, "Different historical release")
        if p.split("/")[-1] in exceptions:
            continue
        publications[code, period][day].append(p)
        title = naming(item)
        state, name = row["status"], row["name"]
        org = str(item[5])
        identity[p] = dict(code=code, period=period, day=day, title=title, org=org, name=name, status=state, supports=[])
        if state == "direct" and row["complete"] and name and title == "unmarked":
            anchors[code, org, name].append((period, day, p))
    for p, r in additional:
        if r["status"] == "direct" and r["title"] == "unmarked" and r["name"]:
            anchors[r["code"], r["org"], r["name"]].append((r["period"], r["day"], p))
    for p, r in identity.items():
        if r["status"] == "name_only" and records[p]["complete"] and r["name"]:
            options = anchors.get((r["code"], r["org"], r["name"]), [])
            r["supports"] = sorted({key for period, day, key in options if period < r["period"] and day < r["day"]})
            if r["supports"]:
                r["status"] = "earlier"
    return identity, publications


def obstacle(paths, records, identity, *, strict=True):
    if not paths:
        return "absent"
    if len(paths) > 1:
        return "tie"
    key, = paths
    if identity[key]["title"] == "cancelled":
        return "cancelled"
    row = records[key]
    if not row["complete"]:
        return "reader_error"
    if any(row["conflict"]):
        return "conflicting_fields"
    if not row["common"]:
        return "no_common_field"
    if strict and identity[key]["status"] not in ("direct", "earlier"):
        return "identity"
    return ""


def flags(identity):
    return Counter(r["status"] for r in identity.values())
