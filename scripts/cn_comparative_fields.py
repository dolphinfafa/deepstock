"""Freeze company, period, signed row positions and every conflicting reading before comparing any provider values."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import DATES, INVENTORY, ROOT, manifest
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_advanced_fields import documents
from scripts.cn_comparative_scope import positions as statement_rows
from scripts.cn_prior_annual_fields import common
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_advanced_evidence import LOCKS
from scripts.report_cn_advanced_physical import corroborate
from scripts.report_cn_comparative_positions import controls as guards
from scripts.report_cn_dated_repairs import load, pin, require
from scripts.report_cn_prior_readings import expanded


HELD_SOURCES = {
    "server": ["3044fe76c2706afea377803a07feb8209bde62f268918897221c981fbfbc9586",
                "b918713350a924c9bdccade04fbdddcf831b27b3ed8897f37278ce17fe9c9ed1"],
    "large": ["78ceee37b7b11b31771e67f8140c1e4b4924f20bb81a6944fa4bfec3244b6e3a",
               "d059cb17e2f20f40616bebb953c85d635a913138d4de64c4e9956fedf0aac769"],
    "previous": ["8c0072339c8ad25a608e40a9ee0e356656fc9faae9a8ded7c034727b7ed2a21c",
                  "066af8e6dce858d08de2ec83614e6645dd9fc848f1a0ce55740bc44140c782b1"],
}
READERS = ("pdfium", "pypdf")
EXPLICIT = {"explicit_before_first", "explicit_after_first"}
USABLE = {"direct", "earlier"}


HELD_POSITIONS = {
    "server": "50e1812184ed8c7b3799b07905c3bcb3d12471b7c562389709b472502265106d",
    "large": "ac101975b1b97f4481ec38f8e279b45abae06ccbadcdab780b2d9a5924e82d91",
    "previous": "d1fb18921eb9cfdd28a47d435d67998e40e0c31efec2d7ae0943033ec2467b80"
}


def attach_positions(inputs, files, subset, tested):
    """Bind every statement page to the same source packet, keeping both existing vetoes."""
    expected = set()
    for path, input_row in inputs.items():
        record = subset[path]
        require(path not in tested and record["source_record"] == pin(input_row), "Different reading or source")
        tested.add(path)
        statements = list(statement_rows(input_row)) if input_row["complete"] else []
        pages = sorted({r[2] for r in statements})
        shared = sorted({r[2] for r in statements if r[5]})
        blocked, signed = [], []
        if pages:
            item = files[path]
            expected.add(path)
            observed = item["observations"]
            require(item["source"] == record["source"] and item["version"] == record["source_record"]
                    and pages == [p[0] for p in observed] and shared == [p[0] for p in observed if p[1]]
                    and all(0 < n <= record["pages"] for n in pages), "Different issuer page or shared status")
            blocked, signed = guards(item)
            require(all(not p[1] or p[6] != "unshared" for p in observed), "Lost shared position")
        record.update(statement_pages=pages, shared_statements=shared, scope_blocked=blocked, signed_blocked=signed)
    require(expected == files.keys(), "Wrong set of statement pages")


def verify_positions(base, subset, sources, keys):
    """Check the order of every native and physical candidate. Keep the initial flags and extra controls distinct."""
    require(keys.keys() == sources.keys(), "Missing or extra position register")
    tested = set()
    for scope, proof in keys.items():
        key, ledger = sources[scope]
        info = open_register(base / ROOT / "positions", proof)
        inputs = expanded(open_register(base / ROOT / "readings", key))
        require(info["examined"] == len(inputs) == INVENTORY[scope][0] and info["archive"] == key
                and info["host"] == ("server" if scope == "server" else "quantitative")
                and info["ledger"] == ledger and info["versions"] == VERSIONS and info["scope"] == scope
                and not info["provider_values_used"] and not info["outcomes_examined"] and not info["input_changes"]
                and info["holdout_locked"] and not info["strategy_input_approved"],
                "Different source or position population")
        files = info["records"]
        attach_positions(inputs, files, subset, tested)
    require(tested == subset.keys(), "Uninspected reading")


def register(base, scope, sources, titles):
    key, ledger = sources[scope]
    packet = open_register(base / ROOT / "readings", key)
    host = "server" if scope == "server" else "quantitative"
    subset = manifest(base, scope)
    entries, receipts = packet["records"], packet["ledger"]
    require(not packet["returns_examined"] and not packet["strategy_input_approved"] and packet["holdout_locked"]
            and packet["host"] == host and packet["versions"] == VERSIONS
            and packet["source"] == INVENTORY[scope][-1] and pin(receipts) == ledger
            and receipts.keys() == entries.keys() == subset.keys() and packet["secondary"].keys() <= subset.keys()
            and pin({p: r["proof"] for p, r in entries.items()}) == packet["texts"], "Changed reading set")
    final = expanded(packet)
    for path, row in final.items():
        code, period, stamp, label, size = titles[path]
        source, received, nbytes = receipts[path]
        require(DIGEST.fullmatch(source) and DIGEST.fullmatch(row["proof"]) and row["source"] == source
                and subset[path] == [period, code, size] and (row["period"], row["code"]) == (period, code)
                and label in {"unmarked", "cancelled", "qualified", "revised"}
                and period < stamp == path[10:20].replace("-", "") and nbytes > 0
                and datetime.fromisoformat(received).utcoffset() is not None, "Unverified original receipt")
        require(row["complete"] == bool(row["physical"]) and (not row["physical"]
                or row["physical"]["proof"] == row["proof"] and row["physical"]["source"] == source),
                "Incomplete native position or wrong attachment")
    return entries, final, {k: v["outcome"] for k, v in packet["secondary"].items()}


def quarter(row):
    """Do not silently convert an annual sum discrepancy into a rounded match."""
    if row["period"][4:] != "1231":
        require(not row.get("quarters") and not (row["physical"] or {}).get("quarter"), "Unexpected annual grid")
        return "interim"
    views = [row[k] for k in READERS]
    quarters, competing = common(views, "quarters", row["complete"])
    values, conflict = common(views, "cells", row["complete"])
    tested = bool(quarters and values and not competing and not conflict)
    equal = tested and {r[-1] for r in quarters} == {r[-1] for r in values}
    comparison = (row["physical"] or {}).get("quarter")
    require((row["quarters"], row["competing"], row["common"], row["conflict"]) ==
            (quarters, competing, values, [conflict]) and tested == row["checked_sum"] == bool(comparison)
            and equal == row["balanced"], "Annual comparison changed")
    if competing:
        return "competing"
    if not tested:
        return "no_total" if quarters else "no_quarters"
    require((comparison["distance"] == "equal") == equal and not (comparison["opposite"] and comparison["zero"]),
            "Wrong quarterly sum classification")
    return "opposite" if comparison["opposite"] else ("zero" if comparison["zero"] and not equal
                                                     else comparison["distance"])


def cells(row, *, include_layout):
    """Bind the three interim roles only within a single common row. Annual copies stay separate."""
    interim = not row["period"].endswith("1231")
    all_rows = []
    for page, name, value, *remaining in row["common"]:
        require(len(remaining) == (2 if interim else 0), "Unexpected label or field count")
        previous, former = remaining if interim else (None, None)
        require((former is not None) == (name in EXPLICIT)
                and (previous is not None) == (interim and name != "cumulative_only"),
                "Ambiguous or missing signed column")
        all_rows.append(["native", page, name, value, previous, former])
    if include_layout and row["physical"]:
        for page, name, value, previous in row["physical"]["common"]:
            all_rows.append(["layout", page, name, value, previous if interim else None, None])
    require(not all_rows or row["complete"], "Incomplete shared row")
    for _, page, _, value, previous, former in all_rows:
        require(0 < page <= row["pages"] and DIGEST.fullmatch(value)
                and all(v is None or DIGEST.fullmatch(v) for v in (previous, former)), "Unverified shared position")
    return all_rows


def amounts(rows):
    groups = [sorted({row[j] for row in rows if row[j] is not None}) for j in (3, 4, 5)]
    require(all(not r[5] or r[4] and r[2] in EXPLICIT for r in rows), "Detached before value")
    unique = [v[0] if len(v) == 1 else None for v in groups]
    shared = [r[:3] for r in rows if r[3:5] == unique[:2] and r[4]]
    explicit = [r[:3] for r in rows if r[3:6] == unique and r[5]]
    require(not explicit or shared, "No paired location for the earlier amount")
    return dict(current=unique[0], compared=unique[1] if shared else None, before=unique[2] if explicit else None,
                pair_locations=shared, before_locations=explicit, conflicting=any(len(v) > 1 for v in groups))


def reading(paper, row):
    native = cells(row, include_layout=False)
    combined = cells(row, include_layout=True)
    first, joint = amounts(native), amounts(combined)
    distance = quarter(row)
    checked = corroborate(paper, row, row["physical"]) if row["complete"] else paper
    warnings = set(checked["warnings"])
    if joint["conflicting"]:
        warnings.add("competing_values")
    if joint["current"] is None:
        warnings.add("no_shared_column")
    if joint["before"] is None and any(v[5] for v in combined):
        warnings.add("ambiguous_before")
    if distance not in {"interim", "no_total", "no_quarters", "equal"}:
        warnings.add("quarter_warning")
    require(first["current"] == paper["value"] and (warnings or joint["current"] == checked["value"])
            and (not joint["before"] or joint["compared"]) and set(paper["warnings"]) - {"no_shared_column"}
            <= warnings, "Lost a native warning or changed a unique value")
    return dict(code=paper["code"], period=paper["period"], stamp=paper["stamp"], label=paper["label"],
                source=row["source"], text=row["proof"], complete=row["complete"], pages=row["pages"],
                publisher=paper["status"], anchors=paper["anchors"], legal=row["name"], quarter=distance,
                native=first, combined=joint, locations=[x[:3] for x in combined],
                native_warnings=paper["warnings"], warnings=sorted(warnings), source_record=pin(row))


def link(rows):
    for path, row in rows.items():
        require((row["publisher"] == "earlier") == bool(row["anchors"]), "Missing or unexpected earlier name")
        for anchor in row["anchors"]:
            original = rows[anchor]
            require(anchor != path and original["publisher"] == "direct" and original["label"] == "unmarked"
                    and original["complete"] and original["period"] < row["period"] and original["stamp"] < row["stamp"]
                    and row["code"] == original["code"] and row["legal"] == original["legal"] and row["legal"],
                    "Later, indirect or unrelated identity")


def compile_set(base, sources, positions):
    require(sources.keys() <= INVENTORY.keys(), "Unknown collecting host")
    titles = load(base / ROOT / "dates", DATES)["titles"]
    original, final, supplemental = {}, {}, {}
    for scope in sorted(sources):
        native, checked, supplements = register(base, scope, sources, titles)
        require(not native.keys() & original.keys(), "Overlapping receipt sets")
        original.update(native)
        final.update(checked)
        supplemental.update(supplements)
    require(len(final) == sum(INVENTORY[k][0] for k in sources)
            and (sources.keys() != INVENTORY.keys() or final.keys() == titles.keys()), "Wrong filing population")
    papers = documents(final, titles)
    rows = {p: reading(papers[p], r) for p, r in sorted(final.items())}
    link(rows)
    verify_positions(base, rows, sources, positions)
    return dict(records=rows, sources=sources, positions=positions, titles=DATES, native=pin(original), expanded=pin(final),
                supplemental=supplemental, provider_values_used=False, **LOCKS)


def clean(row, level):
    """Apply the two additional checks to all original and physical candidates, never reversing an existing veto."""
    require(level in {"native", "combined", "scope", "signed"}, "Unknown evidence level")
    if row["publisher"] not in USABLE or row["label"] != "unmarked" or not row["complete"]:
        return False
    if row["warnings"] or (level == "native" and row["native_warnings"]):
        return False
    if level in ("scope", "signed") and row[level + "_blocked"]:
        return False
    key = "native" if level == "native" else "combined"
    return bool(row[key]["current"] and not row[key]["conflicting"])


def support(rows, level):
    key = "native" if level == "native" else "combined"
    good = [r for r in rows.values() if clean(r, level)]
    return dict(current=len(good), paired=sum(bool(r[key]["compared"]) for r in good),
                before=sum(bool(r[key]["before"]) for r in good))


LEVELS = ("native", "combined", "scope", "signed")


def counts(rows):
    group = list(rows.values())
    return dict(files=len(group), total_pages=sum(v["pages"] for v in group), complete=sum(v["complete"] for v in group),
                issuers=Counter(v["publisher"] for v in group), quarters=Counter(v["quarter"] for v in group),
                issues=Counter(w for x in group for w in x["warnings"]),
                native=sum(bool(v["native"]["current"]) for v in group),
                combined=sum(bool(v["combined"]["current"]) for v in group),
                paired=sum(bool(v["combined"]["compared"]) for v in group),
                before=sum(bool(v["combined"]["before"]) for v in group),
                supported={level: support(rows, level) for level in LEVELS})


HELD_FIELDS = "25cb956d8689d431c7aaa2894a89acc15a54389b5b4556eaaab739b78c7bd546"


def held(base, *, save=False):
    """Replay only the three complete collections. Do not join this subset to monthly observations."""
    data = compile_set(base, HELD_SOURCES, HELD_POSITIONS)
    require(pin(data) == HELD_FIELDS and len(data["records"]) == 1109, "Different subset of available filings")
    if save:
        require(persist(base / ROOT / "fields-held", data) == HELD_FIELDS, "Conflicting subset")
    return dict(proof=HELD_FIELDS, **counts(data["records"]), full_register=False, provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(held(**vars(cli.parse_args())), sort_keys=True))
