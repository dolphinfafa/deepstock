"""Freeze the original source checks for all caption results before consulting any monthly amount."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.cn_comparative_fields import register
from scripts.cn_comparative_retained import SPECIAL
from scripts.report_cn_statement_captions import CAPTIONS, records, verified
from scripts.report_cn_unit_controls import (
    ALL, BATCH, CONTROL, DATES, DEFAULT, FIELDS, LOCKS, REGISTRY, ROOT, SEPTEMBER, load, pin, precision, require,
)
from scripts.report_cn_unit_months import AUDIT as PRIOR, REVIEW


READINGS = {
    "server": "cfdac3418684eef5678a8741bcf74df80ffaaf9ca2f16bc0a02ca2f6d1ae9e80",
    "quantitative": "1dfd4e691c683a6fae90432feeccee8adec4872190c0561e4edc79eae60a9b13",
}
AUDIT = "caption-controls"


def unique_codes(papers):
    accounts = defaultdict(dict)
    for r in papers.values():
        if r["publisher"] == "direct" and r["legal"] and r["label"] == "unmarked" and r["complete"]:
            dates = accounts[r["legal"]]
            dates[r["code"]] = min(r["stamp"], dates.get(r["code"], r["stamp"]))
    return accounts


def confirmed(paper, printed, sources, identities):
    """Keep the original earlier-identity decision and require independent printed corroboration."""
    name, code = paper["legal"], paper["code"]
    if (paper["publisher"] != "earlier" or not name or printed != name or code in SPECIAL
            or not paper["anchors"]):
        return False
    known = {c for c, stamp in identities.get(name, {}).items() if stamp < paper["stamp"]}
    if known != {code}:
        return False
    years = set()
    for p in paper["anchors"]:
        other = sources[p]
        require(other["publisher"] == "direct" and other["complete"] and other["label"] == "unmarked"
                and other["legal"] == name and other["code"] == code and other["period"] < paper["period"]
                and other["stamp"] < paper["stamp"], "Unverified original legal identity")
        years.add(other["period"])
    return len(years) >= 2


def judge(row, native, paper, position, september, sources, identities):
    out = dict(pair=None, status="unresolved", reasons=[], restricted_pair=None)
    if position["result"] not in ("exact", "coarse"):
        return out
    control = precision(row, paper, position, september)
    out.update(control)
    if row != native or paper["code"] in SPECIAL:
        reason = "legacy" if row != native else "transition"
        out["reasons"].append(reason)
        out.update(status=reason, pair=None)
    if (position["result"] == "exact" and out["reasons"] == ["issuer"] and row["status"] == "name_only"
            and confirmed(paper, position["issuer"], sources, identities)):
        # The original direct-code control remains rejected. Keep this as a separate sensitivity.
        out["restricted_pair"] = [position["printed"][0], None if row["period"].endswith("1231")
                                  else position["printed"][1]]
    return out


def inspect(base):
    baseline = load(base / ROOT / REGISTRY, CONTROL)
    units = load(base / ROOT / PRIOR, REVIEW)
    fields = load(base / ROOT / "fields", FIELDS)
    september = load(base / ROOT / ALL, SEPTEMBER)
    titles = load(base / ROOT / "dates", DATES)["titles"]
    require(baseline["fields"] == FIELDS and baseline["september"] == SEPTEMBER and fields["titles"] == DATES
            and units["initial"] == CONTROL and september["fields"] == FIELDS
            and all(not v["provider_values_used"] and not v["input_changes"]
                    for v in (baseline, units, fields, september)), "Different original controls")
    papers = fields["records"]
    identities = unique_codes(papers)
    entries = {}
    for host, key in READINGS.items():
        batch = load(base / ROOT / CAPTIONS, key)
        first, precise = records(base, host)
        choices = verified(batch, host, first, precise)
        for s in BATCH[host]:
            native, final, _ = register(base, s, fields["sources"], titles)
            for p in sorted(choices.keys() & final.keys()):
                old = baseline["records"][p]
                q = units["records"].get(p)
                reading = batch["records"][p]
                row = final[p]
                paper = papers[p]
                require(p not in entries and old["status"] == "unavailable" and not old["pair"]
                        and old["scope"] == s and old["original"] == first[p]["original"] == pin(row)
                        and old["period"] == row["period"] == paper["period"]
                        and old["result"] == choices[p]["scope"] and old["check"] == choices[p]["earlier"]
                        and bool(q) == bool(choices[p]["units"]) and (not q or not q["pair"]
                        and q["physical"] == choices[p]["units"] and q["status"] == "unresolved"),
                        "Prior veto was removed or a different position was substituted")
                decision = judge(row, native[p], paper, reading, september["records"].get(p), papers, identities)
                entries[p] = dict(original=pin(row), period=row["period"], reason=old["result"],
                                  source=pin(reading), result=reading["result"], **decision)
        require(choices.keys() <= entries.keys(), "Missing caption decisions")
    require(len(entries) == 405 and sum(v["result"] == "exact" for v in entries.values()) == 119
            and all(not r["pair"] or not r["restricted_pair"] for r in entries.values()), "Changed source totals")
    return dict(initial=CONTROL, units=REVIEW, readings=READINGS, records=entries, provider_values_used=False, **LOCKS)


def report(base, *, save=False):
    packet = inspect(base)
    entries = packet["records"]
    proof = pin(packet)
    if save:
        require(persist(base / ROOT / AUDIT, packet) == proof and load(base / ROOT / AUDIT, proof) == packet,
                "Changed saved controls")
    hits = [v for v in entries.values() if v["result"] == "exact"]
    return dict(proof=proof, tested=len(entries), exact=len(hits),
                status=Counter(v["status"] for v in hits), effects=Counter(x for v in hits for x in v["reasons"]),
                direct=sum(bool(v["pair"]) for v in hits), restricted=sum(bool(v["restricted_pair"]) for v in hits),
                previous=Counter(v["reason"] for v in hits), source_only=True, provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
