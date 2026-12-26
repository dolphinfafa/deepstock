"""Reconcile intervening annuals and standalone-quarter subtotals at the original development dates."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_documents import ANCHORS, PAPERS, YEARS, Y_ADDITIONAL, Y_EXISTING
from scripts.cn_contemporary_directory import start
from scripts.cn_prior_annual_fields import count
from scripts.cn_prior_receipts import flags, identities, merge
from scripts.cn_prior_sample import days, groups, open_register
from scripts.cn_prior_scaled import CODES
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_prior_allocations import MATCHES, relation
from scripts.report_cn_prior_annual_inventory import ALL, REUSED, annual, inventory
from scripts.report_cn_prior_inventory import retained
from scripts.report_cn_prior_matches import indicator, term
from scripts.report_cn_prior_scaled import LEDGERS
from scripts.report_cn_statement_evidence import require

INTERIMS = "69097df58192b8488b069705ffda6f23596378359d8f22870e47f267e00f1c8e"
ANNUAL_UNITS = ("e0375902a0707cf4115e4ed2ec6b4134c907c6b25772169fd3fdaeaca74a3b82",
                "8026ffbfe26598cb16fb477713ff87b8a2f35d7ed261f33573c7db792e05a079")
PROOFS = {
    "server": ("46f0668f247c8a60a423a150ab001ff5e7208643b0d8c9b21a7849cbe810dece", Y_EXISTING,
               "9e375494a89c8b6dba3e89c50e2ab03b78da6b6ad015bc3d2f55f223f2dd8bac"),
    "quantitative": ("bea302c5d2a793069532a71880d801e417224170ab036f0a1de964b342de2f3c", Y_ADDITIONAL,
                     "3f300448ecdebb6e236ffcdcb9bf938acd5b9363b6e656104bed5446f23af1de"),
}


def quarterly(paths, readings, identity, token, prior, earlier, marks, *, strict=True):
    """Interim durations start in January. Require the same annual page in both readings for the four cells."""
    outcome = term(paths, readings, identity, token, strict=strict)
    if outcome != "match":
        return dict(annual=outcome, state="unavailable", flag="none", pages=[])
    r = readings[paths[0]]
    pages = [entry[0] for entry in r["quarters"]]
    if r["competing"] or not r["checked_sum"] or not r["balanced"]:
        state = "conflict" if r["competing"] else "unbalanced" if r["checked_sum"] else "absent"
        return dict(annual=outcome, state=state, flag="none", pages=pages)
    require(prior[4:] in ("0331", "0630", "0930") and r["period"] == prior[:4] + "1231"
            and r["quarters"] and all(len(q) == 9 and q[5] == q[1] and q[8] == token for q in r["quarters"]),
            "Invalid fiscal year or quarterly subtotals")
    column = {"0331": 5, "0630": 6, "0930": 7}[prior[4:]]
    subtotals = {q[column] for q in r["quarters"]}
    require(len(subtotals) == 1, "Multiple quarterly subtotals")
    value, = subtotals
    flag = indicator(marks, value)
    if value == earlier:
        state = "both" if flag != "none" else "prior"
    else:
        state = "comparison" if flag != "none" else "neither"
    return dict(annual=outcome, state=state, flag=flag, pages=pages)


def extend(annual_names, interim_names, reports):
    """Direct, unmarked interim evidence only. A later interim or an earlier inferred name cannot qualify."""
    result = dict(annual_names)
    for p, d in annual_names.items():
        if (d["status"] != "name_only" or not reports[p]["complete"] or d["title"] != "unmarked"
                or not d["name"]):
            continue
        supports = []
        for path, r in interim_names.items():
            if (r["status"] == "direct" and r["title"] == "unmarked" and r["period"] < d["period"]
                    and start(d["day"]) <= r["day"] < d["day"]
                    and all(r[k] == d[k] for k in ("org", "name", "code"))):
                supports.append(path)
        if supports:
            result[p] = dict(d, status="earlier", supports=sorted(supports))
    return result


def harmonized(papers, prior, paths, annual_names):
    if len(paths) != 1:
        return False
    a = annual_names[paths[0]]
    if a["status"] not in ("earlier", "direct") or not a["name"]:
        return False
    for role in ("prior", "current"):
        group = prior["version"][role]["own"]
        if len(group) != 1:
            return False
        r = papers[group[0]]
        if r["status"] not in ("earlier", "direct") or any(a[k] != r[k] for k in ("code", "org", "name")):
            return False
    return True


def compare(row, prior, dates, readings, identity, earlier_names):
    code, year, day, token, cutoff = annual(row)
    paths = days(dates[code, year], day, cutoff)
    require(row["item"] == prior["item"], "Changed comparison or cutoff")
    item = row["item"]
    args = readings, identity, token, item[1], item[3], row["marks"]
    checks = {k: quarterly(paths[k], *args) for k in ("own", "first", "latest")}
    loose = quarterly(paths["own"], *args, strict=False)
    own = checks["own"]
    match = own["annual"] == "match"
    joint = match and prior["supported"]
    name = joint and harmonized(earlier_names, prior, paths["own"], identity)
    direct = match and identity[paths["own"][0]]["status"] == "direct"
    known = own["state"] in ("prior", "both", "comparison", "neither")
    return dict(item=item, group=prior["group"], year=year, day=day, clock=paths, checks=checks, loose=loose,
                own=own["annual"], direct=direct, relaxed=loose["annual"], quarter=own["state"],
                relaxed_quarter=loose["state"], flag=own["flag"], unique=bool(len(paths["own"]) == 1),
                later=bool(paths["revisions"]), first=checks["first"]["annual"], latest=checks["latest"]["annual"],
                latest_quarter=checks["latest"]["state"],
                differs=own["annual"] != checks["latest"]["annual"], joint=joint, same_name=name,
                explicit=joint and prior["explicit"], exact_later=match and prior["exact_earlier"],
                all_direct=direct and prior["both_direct"], reconciled=joint and known,
                joint_side=own["state"] if joint and known else "unverified",
                same_side=own["state"] if name and known else "unverified",
                stable=joint and prior["stable_own"] and not paths["revisions"])


FIELDS = ("own", "relaxed", "direct", "first", "latest", "quarter", "relaxed_quarter", "latest_quarter",
          "later", "differs", "joint", "same_name", "explicit", "exact_later", "flag",
          "all_direct", "reconciled", "joint_side", "same_side", "stable")


def scaled(base, prior, readings, identity, rows):
    results = {}
    for proof in ANNUAL_UNITS:
        doc = open_register(base / PAPERS / "scaled", proof)
        versions = doc["records"]
        require(doc["ledger"] == LEDGERS[YEARS] and not doc["geometry"] and len(versions) == 10
                and versions.keys() == {p for p, v in identity.items() if v["code"] in CODES},
                "Changed annual unit scopes")
        for path, r in versions.items():
            full, who = readings[path], identity[path]
            require(r["digest"] == full["source"] and r["proof"] == full["proof"]
                    and r["identity"] == full["status"] and r["name"] == who["name"]
                    and r["period"] == who["period"] and r["code"] == who["code"],
                    "Different annual receipt or identity for the scaled check")
        checks = []
        for src, line in zip(prior, rows, strict=True):
            code, year, when, value, cutoff = annual(src)
            if code not in CODES:
                continue
            paths = line["clock"]["own"]
            require(len(paths) == 1 and paths[0] in versions and identity[paths[0]]["day"] == when
                    and when < cutoff and line["year"] == year, "Different annual date in scaled subset")
            key = paths[0]
            result = (versions[key]["common"] or {}).get("current")
            state = relation(value, result)
            checked = state == "parent" and result["balanced"] is True
            firm = identity[key]["status"]
            checks.append(dict(item=line["item"], path=key, state=state, checked=checked, identity=firm,
                               verified=checked and firm in ("direct", "earlier") and identity[key]["title"] != "cancelled"))
        results[proof] = dict(paths=len(versions), balanced=sum(bool(r["common"] and r["common"]["current"]["balanced"])
                                                              for r in versions.values()),
                              uses=len(checks), checked=sum(r["checked"] for r in checks),
                              with_identity=sum(r["verified"] for r in checks), issuer=Counter(r["identity"] for r in checks),
                              states=Counter(r["state"] for r in checks), checks=pin(checks))
    return results


def report(base=DEFAULT.parent, save=False):
    packet = open_register(base / ANCHORS / "linked", INTERIMS)
    require(packet["original"] == MATCHES, "Different interim origin")
    rows, dates, entries, old, _, _ = inventory(base)
    versions = {k: resolve(k, retained(base))[1] for k in old}
    require(pin(versions) == REUSED, "Different retained annuals")
    summary = {}
    for use in (False, True):
        readings = merge(base / YEARS, PROOFS, entries, versions, use)
        who, publications = identities(entries, readings)
        expected = {k: {d: sorted(v) for d, v in listing.items()} for k, listing in dates.items()}
        require(publications == expected and len(who) == 343, "Different issuer publication times")
        names = extend(who, packet["identity"], readings)
        records = [compare(r, t, dates, readings, names, packet["identity"])
                   for r, t in zip(rows, packet["records"], strict=True)]
        mismatch = {path: [q["common"], q["quarters"]] for path, q in readings.items()
                    if q["checked_sum"] and not q["balanced"]}
        check = scaled(base, rows, readings, names, records)
        result = dict(interims=INTERIMS, inventory=ALL, proofs={k: v[0] for k, v in PROOFS.items()},
                      identity=names, units=check, separate_precision=True, supplemental=use,
                      records=records, mismatches=mismatch, holdout_locked=True, returns_examined=False,
                      strategy_input_approved=False)
        if save:
            persist(base / YEARS / "linked", result)
        summary["supplemental" if use else "original"] = dict(
            proof=pin(result), before=flags(who), after=flags(names), units=check, readings=count(readings),
            mismatch_issuers=len({who[k]["code"] for k in mismatch}), coverage=groups(records, FIELDS))
    return dict(summary, holdout_locked=True, strategy_input_approved=False, returns_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.save), sort_keys=True))
