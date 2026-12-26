"""Explain printed holder allocations at their own dates without treating a scaled amount as exact fen."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_documents import PAPERS
from scripts.cn_prior_sample import open_register, sample
from scripts.cn_prior_scaled import CODES
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_prior_scaled import REGISTER
from scripts.report_cn_prior_sources import active
from scripts.report_cn_statement_evidence import require

SCALED = "cd8dad11906f653ebff90083b08d392b4748a117ec0a1fe7d484b4c9daebd6ff"
MATCHES = "9db14dc1418bb8d4da55524f33eff058fa8b1d55f326b1f536c52ff7a2a39758"


def relation(value, allocation):
    if not allocation or not value or len(value) != 64:
        return "unresolved"
    observed = sorted(k for k in ("parent", "combined", "other") if allocation[k] == value)
    return "+".join(observed) if observed else "outside"


def allocation(data, path):
    row = data["records"][path]
    extra = data["geometry"].get(path)
    if not extra:
        return row["common"]
    require(row["common"] is None and extra["pdfium"]["allocation"] == extra["pypdf"]["allocation"],
            "No replacement of line readings")
    return extra["pdfium"]["allocation"]


def files(data, identity, paths, item, marks, current):
    result = {}
    code, period, _, earlier, _, _, end, *_ = item
    for path in paths:
        report, source = data["records"][path], identity[path]
        require(report["code"] == source["code"] == code[:6] and report["period"] == source["period"]
                and source["day"] < end and report["name"] == source["name"], "Wrong dated allocation")
        entry = allocation(data, path) or {}
        now, then = entry.get("current"), entry.get("previous")
        old_period = report["period"] == period
        target = now if old_period else then
        role = relation(earlier, target)
        flags = {f: relation(v, target) for f, _, v in marks}
        row = dict(title=source["title"], identity=source["status"], printed=report["identity"],
                   geometry=path in data["geometry"], earlier=role, flags=flags,
                   current=None if old_period else relation(current, now),
                   parent_supported=bool(target and target["balanced"] is True),
                   current_balanced=bool(now and now["balanced"] is True))
        row["separate"] = bool(row["parent_supported"] and sorted(flags.values()) == ["combined", "parent"])
        result[path] = row
    return result


def clean(rows):
    return len(rows) == 1 and all(r["title"] != "cancelled" and r["identity"] in ("direct", "earlier")
                                  and r["parent_supported"] for r in rows.values())


def describe(source, reg, identity, data):
    item = source["item"]
    now = active(source["current"][-1])[1]
    results = {kind: files(data, identity, stamps["own"], item, source["marks"], now)
               for kind, stamps in reg["version"].items()}
    prior, current, then = [results[role] for role in ("prior", "current", "comparison")]
    separated = [r for r in then.values() if r["separate"]]
    directions = {r["flags"]["0"] for r in separated}
    date = item[4] == item[9]
    original = any(r["earlier"] == "parent" and r["parent_supported"] for r in prior.values())
    present = any(r["current"] == "parent" and r["current_balanced"] for r in current.values())
    eligible = date and all(clean(r) for r in (prior, current, then)) and original and present and bool(separated)
    base = [r for group in (prior, current, then) for r in group.values()]
    return dict(item=item, files=results, separated=bool(separated), prior=original, current=present, same_day=date,
                tied=any(len(v) > 1 for v in results.values()), cancelled=any(r["title"] == "cancelled" for r in base),
                zero=next(iter(directions)) if len(directions) == 1 else "none_or_conflict",
                source=source["attributes"]["matches_original"],
                matches_parent=any(r["earlier"] == "parent" for r in separated),
                matches_sum=any(r["earlier"] == "combined" for r in separated),
                printed_with_identity=eligible, geometry=any(r["geometry"] for r in base),
                printed_direct=eligible and all(r["printed"] == "direct" for r in base))


def profile(rows):
    keys = {tuple(r["item"][:6]) for r in rows}
    fields = ("separated", "prior", "current", "same_day", "cancelled", "tied", "zero", "source",
              "matches_parent", "matches_sum", "printed_with_identity", "geometry", "printed_direct")
    table = {}
    for key in fields:
        groups = [{str(r[key]) for r in rows if tuple(r["item"][:6]) == pair} for pair in keys]
        table[key] = dict(pairs=Counter(next(iter(g)) if len(g) == 1 else "varies" for g in groups),
                          months=Counter(str(r[key]) for r in rows))
    return dict(pairs=len(keys), months=len(rows), counts=table)


def report(base=DEFAULT.parent, save=False):
    data = open_register(base / PAPERS / "scaled", SCALED)
    primary = open_register(base / PAPERS / "linked", MATCHES)
    identity = primary["identity"]
    require(pin(data["records"]) == REGISTER and data["records"].keys() == {
        k for k, v in identity.items() if v["code"] in CODES}, "Changed scaled inventory")
    records, other = [], []
    for src, month in zip(sample(base), primary["records"], strict=True):
        require(src["item"] == month["item"], "Different supplier pair or cutoff")
        if month["group"] != "ambiguous":
            continue
        if src["item"][0][:6] in CODES:
            records.append(describe(src, month, identity, data))
        else:
            other.append(month["item"])
    require(len(records) == 98 and len(other) == 45 and len({tuple(r[:6]) for r in other}) == 13,
            "Unexpected group of competing values")
    packet = dict(records=records, outside=other, original=MATCHES, source=SCALED, units_yuan=1000,
                  fen_precision_verified=False, strategy_input_approved=False, returns_examined=False,
                  holdout_locked=True)
    if save:
        persist(base / PAPERS / "scaled", packet)
    return dict(profile=profile(records), outside=len(other), proof=pin(packet),
                strategy_input_approved=False, holdout_locked=True, fen_precision_verified=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.save), sort_keys=True))
