"""Compare all three original positions of the C1 additions, without selecting a version or changing data."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.cn_comparative_titles import directory_symbol
from scripts.cn_other_directory import ROOT
from scripts.cn_prior_text import VERSIONS
from scripts.report_cn_advanced_periods import relative
from scripts.report_cn_other_leads import ANNUAL
from scripts.report_cn_other_readings import (
    ACQUIRED, ADDITIONAL, CONFIRMED, DEFAULT, DIGEST, FOLDER, PUBLIC, SAFETY, load, persist, pin, require, roster,
)
from scripts.report_cn_other_sources import FOLDER as INPUTS, HISTORY, classify
from scripts.report_cn_sign_controls import identify, panel

READINGS = {
    "server": "41092ac1e0cfe7b01bb2244148ce451831620bea03844aa4e7485efecfacafe1",
    "quantitative": "c6c18038a4eef655b738be783f96333ac073784ba63e6e14435aa3d995a846a5",
}
LEADS = {
    "server": "579c9e502ad10ab92e0066ae69b81cc606b593baf1f2c82cafb8751c9711b33c",
    "quantitative": "ea1e085e0278931a55d2cca95a66f7af8efd2d83c076ab0442f927b9ed444f3b",
}
ROLES = {"annual", "current", "interim"}
GROUPS = ("all", "same_amount", "comparative", "other", "normal")


def split(control, acquired):
    """Independently rebuild each original-host assignment, with the annual proof in both roles."""
    require(acquired["host"] == "quantitative" and acquired["request"] == PUBLIC
            and pin(control["missing"]) == ADDITIONAL and acquired["versions"].keys() == control["missing"].keys(),
            "Wrong source inventory")
    held = control["held"]
    require(not held.keys() & acquired["versions"].keys(), "Double receipt")
    periodic = {host: {} for host in READINGS}
    other = {host: {} for host in LEADS}
    for path, (code, period, publication, _) in {**control["reports"], **control["leads"]}.items():
        if path in held:
            sha, size, hosts = held[path]
            require(size > 0 and len(hosts) == 1 and hosts[0] in READINGS, "Ambiguous original host")
            host = hosts[0]
        else:
            sha, stamp, size = acquired["versions"][path]
            require(size > 0 and stamp, "Missing receipt evidence")
            host = "quantitative"
        require(path[10:20].replace("-", "") == publication and DIGEST.fullmatch(sha),
                "Different publication or SHA-256")
        entry = [code, period, publication, sha]
        if path in control["reports"]:
            periodic[host][path] = entry
        else:
            other[host][path] = entry
        if path == ANNUAL:
            require([host, *entry[:3]] == ["server", "600677", "20171231", "20180412"],
                    "Wrong quarter reconciliation")
            other[host][path] = [code, "annual", publication, sha]
    return periodic, other


def source(base, control):
    archive = base / FOLDER
    periodic, other = split(control, load(archive / "receipts", ACQUIRED))
    require(periodic["server"] == roster(base, "server"), "Different server request")
    docs, supplements = {}, {}
    for inputs, requests, folder, key, results in (
            (READINGS, periodic, "readings", "input", docs), (LEADS, other, "leads", "request", supplements)):
        for host, digest in inputs.items():
            packet = load(archive / folder, digest)
            work = requests[host]
            rows = packet["results"]
            require(packet["assignment"] == pin(work) and packet["host"] == host and packet[key] == CONFIRMED
                    and packet["versions"] == VERSIONS and rows.keys() == work.keys() and not rows.keys() & results.keys()
                    and all(packet[k] == v for k, v in SAFETY.items()), "Missing, duplicate or altered readings")
            for path, v in rows.items():
                code, role, day, sha = work[path]
                require(v["source"] == sha and DIGEST.fullmatch(v["text"]), "Missing original or text receipt")
                if folder == "leads":
                    require([v["code"], v["role"], v["publication"]] == [code, role, day], "Wrong lead")
                elif v["complete"]:
                    require(all(DIGEST.fullmatch(v[k]) for k in ("scope", "positions", "extraction"))
                            and (not v["name"] or DIGEST.fullmatch(v["name"])), "Incomplete report evidence")
                results[path] = v
    require(len(docs) == len({v["source"] for v in docs.values()}) == 1532 and len(supplements) == 14
            and docs.keys() & supplements.keys() == {ANNUAL}
            and all(docs[ANNUAL][k] == supplements[ANNUAL][k] for k in ("source", "text")),
            "Different underlying publications")
    return docs, supplements


def witness(v, identity):
    """Keep only the current cumulative parent amount. Suppress reader or route conflicts."""
    if not v["complete"]:
        return dict(current=None, native=False, physical=False, flags=["incomplete"], identity="incomplete", name=None)
    text = {row[2] for row in v["native"] if row[2]}
    table = v["table"]
    rows = list(table["tables"].values())
    physical = {item["printed"][0] for item in rows}
    values = text | physical
    require(all(DIGEST.fullmatch(m) for m in values) and len(v["disputes"]) == 3
            and bool(rows) == (table["status"] != "none"), "Wrong printed reading")
    flags = set()
    if v["disputes"][0] or len(values) > 1 or table["status"] == "different":
        flags.add("dispute")
    if any(v["disputes"][1:]):
        flags.add("other_columns")
    if not physical:
        flags.add("no_table")
    if not text:
        flags.add("no_native")
    if identity != "direct":
        flags.add("issuer_" + identity)
    if any(t["issuer"] and t["issuer"] != v["name"] for t in rows):
        flags.add("preparer")
    if any(t["mode"] == "cover" for t in rows):
        flags.add("cover_only")
    if table["original"] in ("currency", "scaled") and not rows:
        flags.add("units")
    current = next(iter(values)) if len(values) == 1 and "dispute" not in flags else None
    return dict(current=current, native=bool(text), physical=bool(physical), identity=identity,
                name=v["name"], flags=sorted(flags))


def catalog(control, docs):
    full = control["reports"]
    require(docs.keys() == full.keys(), "Missing document assignment")
    known = panel({k: (full[k][0], full[k][2], v) for k, v in docs.items() if v["complete"]})
    index = defaultdict(list)
    readings = {}
    for path, v in docs.items():
        c, p, d, z = full[path]
        entry = control["entries"][path][0]
        status, references = identify(v, c, d, known) if v["complete"] else ("incomplete", [])
        kind, title = classify(entry, p)
        require(kind == "report" and p < d and entry[0] == c and entry[1] == path, "Wrong scope")
        index[c, p].append([d, path, title, z])
        readings[path] = dict(issuer=c, period=p, day=d, title=title, related=references, proof=pin(v),
                              **witness(v, status))
    return {k: sorted(v) for k, v in index.items()}, readings


def verdict(paths, digest, readings):
    """Agreement between same-day copies never decides which one was available first."""
    if not paths:
        return "absent"
    items = [readings[k] for k in paths]
    disputed = any("dispute" in o["flags"] for o in items)
    values = {o["current"] for o in items if o["current"]}
    if disputed or len(values) > 1:
        status = "conflict"
    elif not all(o["current"] for o in items):
        status = "incomplete"
    else:
        status = "same" if values == {digest} else "different"
    return ("tie_" if len(paths) > 1 else "") + status


def additional(c, p, d, token, paths, supplements):
    """Check the listed leads separately. Never promote rounded evidence or change the report timeline."""
    choices = []
    for path in paths:
        if path not in supplements:
            continue
        extra = supplements[path]
        require(extra["code"] == c and extra["publication"] == d and p < d, "Lead from another day or issuer")
        field = extra["terms"].get(p)
        if not field:
            status = extra["status"]
        elif field["layout"] == "rounded":
            require(field["step_fen"] == 10000, "Unknown printing precision")
            status = "display_equal" if token == field["display"] else "rounded_unconfirmed"
        elif field["value"] != token:
            status = "different"
        else:
            status = "annual_sum" if path == ANNUAL else "same"
        choices.append([path, status])
    group = {v for _, v in choices}
    if "different" in group:
        return "conflict", choices
    if group & {"same", "annual_sum"}:
        return ("same" if "same" in group else "annual_sum"), choices
    if group == {"display_equal"}:
        return "rounded_only", choices
    return "unresolved", choices


def compare(row, role, record, seq, readings, supplements):
    cut = row["cutoff"]
    v = row["terms"][role]
    c, p, d = record["issuer"], record["period"], record["publication"]
    token = record["amount"]
    require(record["role"] == role and c == directory_symbol(row["code"], d) and p < d < cut
            and all(v[k] == record[k] for k in ("period", "publication", "missing"))
            and not v["gaps"] and DIGEST.fullmatch(token), "Unmatched component")
    status, visible = relative(seq, d, cut)
    series = [x[1] for x in visible]
    exact = [path for date, path, *_ in visible if date == d]
    require(status == v["status"] and series == v["series"] and exact == v["exact"]
            and all((readings[path]["issuer"], readings[path]["period"], readings[path]["day"]) == (c, p, day)
                    for day, path, *_ in visible), "Inconsistent report order")
    early = [path for day, path, *_ in visible if day < d]
    late = [path for day, path, *_ in visible if day > d]
    first = [path for day, path, *_ in visible if day == visible[0][0]]
    last = [path for day, path, *_ in visible if day == visible[-1][0]]
    a, b, z = [verdict(x, token, readings) for x in (exact, first, last)]
    changed = len({readings[k]["current"] for k in series if readings[k]["current"]}) > 1
    known_difference = any(readings[k]["current"] not in (None, token) for k in series)
    groups = {k: verdict([k], token, readings) for k in series}
    flags = {f for k in exact for f in readings[k]["flags"]}
    if len(exact) != 1:
        flags.add("tied" if exact else "absent")
    if len(series) > 1:
        flags.add("versions")
    if any(readings[path]["title"] != "unmarked" for path in exact):
        flags.add("marked")
    if a not in ("same", "tie_same"):
        flags.add("unconfirmed")
    leads, evidence = None, []
    if not exact:
        paths = [path for path, _ in v["same_day"] if path in supplements]
        leads, evidence = additional(c, p, d, token, paths, supplements)
    unique = readings[exact[0]] if len(exact) == 1 else None
    return dict(issuer=c, period=p, publication=d, added=record["missing"], amount=token, status=status,
                exact=exact, series=series, days=[x[0] for x in visible], by_path=groups, match=a, first=b, last=z,
                before=len(early), after=len(late), changed=changed, difference=known_difference,
                all_versions=bool(series) and set(groups.values()) == {"same"},
                physical=bool(unique and unique["physical"] and a == "same"),
                native=bool(unique and unique["native"] and a == "same"),
                identity=unique["identity"] if unique else None, name=unique["name"] if unique else None,
                flags=sorted(flags), alerts=record["alerts"], supplemental=leads, evidence=evidence)


def calculation(row, record, series, readings, supplements):
    require(all(row[k] == record[k] for k in ("code", "cutoff", "category", "normal", "sign_review"))
            and row["terms"].keys() == record["terms"].keys() == ROLES, "Different issuer-month or roles")
    terms = {k: compare(row, k, r, series.get((r["issuer"], r["period"]), []), readings, supplements)
             for k, r in record["terms"].items()}
    parts = list(terms.values())
    issues = {f for t in parts for f in t["flags"]}
    names = {t["name"] for t in parts if t["name"]}
    if len(names) > 1:
        issues.add("different_names")
    return dict(code=row["code"], cutoff=row["cutoff"], category=row["category"], normal=row["normal"], terms=terms,
                flags=sorted(issues), total=record["total"], warnings=record["warnings"], sign_review=row["sign_review"])


def distinct(uses):
    out = {}
    for t in uses:
        key = t["issuer"], t["period"], t["publication"]
        if key in out:
            r = out[key]
            require(all(r[k] == t[k] for k in ("added", "amount", "exact", "match", "physical", "native", "identity",
                                                "supplemental", "evidence")), "Different readings at one date")
        else:
            out[key] = t
    return list(out.values())


def count(terms):
    return dict(size=len(terms), exact=Counter(t["match"] for t in terms), physical=sum(t["physical"] for t in terms),
                native=sum(t["native"] for t in terms), both=sum(t["physical"] and t["native"] for t in terms),
                leads=Counter(t["supplemental"] for t in terms if t["supplemental"]),
                identities=Counter(t["identity"] for t in terms if t["identity"]))


def cohort(records, group):
    selected = [r for r in records if group == "all" or r["category"] == group or (group == "normal" and r["normal"])]
    terms = [t for r in selected for t in r["terms"].values()]
    whole = Counter()
    for r in selected:
        seq = list(r["terms"].values())
        statuses = {t["match"] for t in seq}
        whole["unique"] += all(len(t["exact"]) == 1 for t in seq)
        whole["same"] += statuses == {"same"}
        whole["with_ties"] += statuses <= {"same", "tie_same"}
        whole["with_evidence"] += all(t["match"] in ("same", "tie_same")
                                      or t["supplemental"] in ("same", "annual_sum") for t in seq)
        whole["physical"] += all(t["physical"] for t in seq)
        whole["native"] += all(t["native"] for t in seq)
        whole["both"] += all(t["physical"] and t["native"] for t in seq)
        whole["first"] += all(t["first"] == "same" for t in seq)
        whole["last"] += all(t["last"] == "same" for t in seq)
        whole["all_versions"] += all(t["all_versions"] for t in seq)
        whole["changed"] += any(t["changed"] for t in seq)
        whole["difference"] += any(t["difference"] for t in seq)
        whole["unflagged"] += not r["flags"]
        whole["added_same"] += all(t["match"] == "same" for t in seq if t["added"])
    return dict(months=len(selected), whole=whole, keys=count(distinct(terms)), uses=count(terms))


def stats(records, readings):
    uses = [t for r in records for t in r["terms"].values()]
    require(len(uses) == 6081 and len(distinct(uses)) == 1326
            and {path for t in uses for path in t["series"]} == readings.keys(),
            "Unaccounted calculations, positions or publications")
    summary = {group: cohort(records, group) for group in GROUPS}
    summary["positions"] = {}
    for label, flag in (("added", True), ("existing", False)):
        terms = [t for t in uses if t["added"] == flag]
        summary["positions"][label] = dict(keys=count(distinct(terms)), uses=count(terms))
    summary["versions"] = dict(first=Counter(t["first"] for t in uses), last=Counter(t["last"] for t in uses),
                               status=Counter(t["status"] for t in uses), earlier=sum(bool(t["before"]) for t in uses),
                               later=sum(bool(t["after"]) for t in uses), difference=sum(t["difference"] for t in uses),
                               changed=sum(t["changed"] for t in uses), all_versions=sum(t["all_versions"] for t in uses),
                               later_difference=sum(t["last"] == "different" and t["after"] > 0 for t in uses))
    summary["flags"] = Counter(flag for r in records for flag in r["flags"])
    summary["documents"] = dict(identities=Counter(v["identity"] for v in readings.values()),
                                flags=Counter(flag for v in readings.values() for flag in v["flags"]),
                                values=sum(bool(v["current"]) for v in readings.values()),
                                physical=sum(bool(v["current"] and v["physical"]) for v in readings.values()),
                                native=sum(bool(v["current"] and v["native"]) for v in readings.values()))
    return summary


def report(base=DEFAULT, *, save=False):
    control = load(base / ROOT / "confirmed", CONFIRMED)
    history = load(base / INPUTS / "history", HISTORY)
    require(control["sources"][1] == HISTORY and len(history["records"]) == len(control["rows"]) == 2027,
            "Different calculation archive")
    docs, supplements = source(base, control)
    series, readings = catalog(control, docs)
    records = [calculation(row, v, series, readings, supplements)
               for row, v in zip(control["rows"], history["records"], strict=True)]
    require({path for r in records for t in r["terms"].values() for path, value in t["evidence"]} == supplements.keys()
            and len({(r["code"], r["cutoff"]) for r in records}) == len(records), "Missing leads or duplicate months")
    summary = stats(records, readings)
    packet = dict(sources=[CONFIRMED, HISTORY, ACQUIRED, READINGS, LEADS], documents=readings, records=records,
                  summary=summary, **SAFETY)
    if save:
        persist(base / FOLDER / "comparison", packet)
    return dict(proof=pin(packet), **summary, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
