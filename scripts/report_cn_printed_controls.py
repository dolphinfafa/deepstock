"""Validate the same-report company name against the original dates, printed codes and contrary evidence."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.cn_comparative_fields import READERS, register
from scripts.cn_comparative_retained import SPECIAL
from scripts.cn_prior_fields import company
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_printed_names import BATCH, DIRECT, REGISTER
from scripts.report_cn_unit_controls import DATES, DEFAULT, FIELDS, LOCKS, ROOT, load, persist, pin, require


SOURCES = {
    "server": "24ee52b8058c8cc548c11edcf06aa229f320dfc9a25f02345dc33d49e2353102",
    "quantitative": "a4a6e37b9998340f1f8aa4c1efe57549354224f0f8dfc5df393d80ea9de2349e",
}
AUDIT = "legal-controls"


def controls(base, papers, sources, titles):
    outputs = {}
    for host, proof in SOURCES.items():
        data = load(base / ROOT / REGISTER, proof)
        require(data["host"] == host and not data["provider_values_used"]
                and set(data["original"]) == set(BATCH[host]) and all(data[k] == v for k, v in LOCKS.items()),
                "Unknown name evidence")
        local = set()
        for scope in BATCH[host]:
            native, rows, _ = register(base, scope, sources, titles)
            before = {p: r for p, r in rows.items() if r["status"] == "uncertain_name"}
            require(pin(before) == data["original"][scope] and not outputs.keys() & before.keys(),
                    "Changed initial uncertainty")
            for p, row in before.items():
                hit = data["records"][p]
                original = papers[p]
                require(pin(row) == hit["origin"] == original["source_record"] and hit["scope"] == scope
                        and original["publisher"] == "uncertain_name" and not original["legal"]
                        and not original["anchors"] and [original[k] for k in ("code", "period", "stamp", "label")]
                        == titles[p][:4], "Unrelated name or prior anchor")
                codes = [row[k]["identity"] for k in READERS]
                require(company(*codes) == ("uncertain_name", None), "Earlier issuer conflict")
                direct = row["complete"] and all(r["printed"] in DIRECT and r["corrected"] == "exact" for r in codes)
                require(bool(hit["source"]) == direct and (not direct or hit["source"] == row["proof"]),
                        "Ineligible name review or wrong text")
                if hit["status"] == "corroborated":
                    confirm(row, hit)
                else:
                    require("legal" not in hit, "Unsupported legal identity")
                outputs[p] = dict(proof=pin(hit), reading=hit["status"], name=hit.get("legal"),
                                  short=hit.get("short"), legacy=row != native[p])
                local.add(p)
        require(local == data["records"].keys(), "Missing or repeated name reading")
    require(outputs.keys() == {p for p, r in papers.items() if r["publisher"] == "uncertain_name"}
            and len(outputs) == 327 and sum(bool(v["name"]) for v in outputs.values()) == 152,
            "Changed full name population")
    return outputs


def confirm(row, hit):
    name = hit["legal"]
    positions = hit["positions"]
    roles, pages = {v[0] for v in positions}, {v[1] for v in positions}
    require(row["complete"] and hit["source"] == row["proof"] and DIGEST.fullmatch(name)
            and len(hit["checks"]) == 2 and all(DIGEST.fullmatch(v) for v in hit["checks"])
            and hit["names"] == 1 and 2 <= len(roles) and roles <= {"intro", "cover", "preparer"}
            and roles == set(hit["categories"]) and len(pages) == hit["pages"] >= 2
            and all(0 < n <= row["pages"] and sig == name and small is hit["short"] and
                    (kind != "cover" or n == 1) and (kind != "intro" or n <= 15)
                    for kind, n, sig, small in positions)
            and any(a[1] != b[1] and a[0] != b[0] for a in positions for b in positions),
            "Inconsistent printed identity or only a single source location")
    for k in READERS:
        old = row[k]["identity"]
        require(old["printed"] in DIRECT and old["corrected"] == "exact"
                and old["original"] not in ("other", "multiple") and old["legal"] in (None, name),
                "Conflicting, undated or indirect identity")


def dated(papers, findings):
    dates, names, aliases = defaultdict(list), defaultdict(list), defaultdict(list)
    for p, r in papers.items():
        code, period, stamp = (r[k] for k in ("code", "period", "stamp"))
        dates[code, period, stamp].append(p)
        current = findings.get(p, {})
        name = r["legal"] if r["publisher"] == "direct" else current.get("name")
        if name and r["complete"] and r["label"] == "unmarked":
            names[name].append((stamp, code))
            aliases[code].append((stamp, name))
    results = {}
    for p, item in sorted(findings.items()):
        doc, name = papers[p], item["name"]
        code, period, stamp = (doc[k] for k in ("code", "period", "stamp"))
        reasons, historical = [], False
        if name:
            if item["legacy"]:
                reasons.append("legacy")
            if doc["label"] != "unmarked":
                reasons.append("title")
            if code in SPECIAL:
                reasons.append("transition")
            if dates[code, period, stamp] != [p]:
                reasons.append("tie")
            if any(t <= stamp and v != code for t, v in names[name]):
                reasons.append("other_code")
            if any(t == stamp and v != name for t, v in aliases[code]):
                reasons.append("other_name")
            historical = any(t < stamp and v != name for t, v in aliases[code])
        results[p] = dict(item, source=pin(doc), reasons=reasons, different_earlier=historical,
                          eligible=bool(name) and not reasons)
    return results


def inspect(base):
    original = load(base / ROOT / "fields", FIELDS)
    titles = load(base / ROOT / "dates", DATES)["titles"]
    require(original["titles"] == DATES and not original["provider_values_used"] and not original["input_changes"],
            "Wrong original documents")
    papers = original["records"]
    checks = controls(base, papers, original["sources"], titles)
    return dict(records=dated(papers, checks), sources=SOURCES, original=FIELDS, provider_values_used=False, **LOCKS)


def report(base, *, save=False):
    packet = inspect(base)
    proof = pin(packet)
    if save:
        require(persist(base / ROOT / AUDIT, packet) == proof and load(base / ROOT / AUDIT, proof) == packet,
                "Changed printed code controls")
    items = packet["records"].values()
    return dict(proof=proof, sources=Counter(v["reading"] for v in items), eligible=sum(v["eligible"] for v in items),
                status=Counter(k for v in items for k in v["reasons"]),
                historical=sum(v["different_earlier"] for v in items),
                eligible_with_prior_name=sum(v["eligible"] and v["different_earlier"] for v in items),
                short=sum(bool(v["eligible"] and v["short"]) for v in items), **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
