"""Evaluate all new control pairs retrospectively after preserving the independent earlier-only comparison."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from deepstock.data.store import write_json
from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin
from scripts.report_sec_attachment_spacing import SPACING
from scripts.report_sec_exhibit_alignment import ALIGNMENT, fixed, result
from scripts.report_sec_primary_windows import PROOF as WINDOWS, locked
from scripts.report_sec_spacing_earlier import EARLY, require, selection


COMPARISON = "275e00590a0bbd74224773ce7281a5c3f11733bb1675714e20c60664b7cdc17f"


def contrast(view, entry, opening, match, facts, old, timing):
    form, last, before = entry["form"], entry["latest"], entry["end"]
    actual, candidates = match["current"], match["candidates"]
    version = entry["version"]
    require(view["paired"] and view["end"] == last and view["strict"] == entry["strict"]
            and all(c["version"] == version and c["form"] == form and c["end"] == end
                    for name, end in (("main", last), ("prior", before)) for c in view[name])
            and form not in old["readings"] and form not in timing["forms"], "Different supplementary locations")
    link = bool(opening["source"] and opening["source"]["version"] == version)
    if link:
        require(not any(c["form"] == form for c in opening["cells"]), "Unexpected pre-existing cell")
    check = dict(form=form, strict=entry["strict"], earlier=entry["status"], same_file=link,
                 prior_coverage=bool(old["readings"]), earlier_joint=old["four"], earlier_matched=old["matched"],
                 timing=old["possible"], joint=old["joint"], sec=timing["sec"], values={}, status="no_report")
    if not actual:
        return check
    if form != actual["form"]:
        return dict(check, status="other_duration")
    if actual["period"] != last:
        return dict(check, status="other_end")
    require(facts["form"] == opening["form"] == form, "Different accounting duration")
    check["values"]["current"] = result(view["main"], facts, "current")
    if len(candidates) != 1 or candidates[0]["period"] != before:
        return dict(check, status="no_earlier" if len(candidates) != 1 else "other_prior")
    for role in ("prior", "copy"):
        check["values"][role] = result(view["prior"], facts, role)
    states = {v for group in check["values"].values() for v in group.values()}
    check["status"] = ("multiple_issuers" if not facts["all_single"] else "different" if "different" in states
                       else "matched" if states == {"same"} else "unresolved")
    return check


def compare(output):
    priority = locked(output / "spacing-earlier", EARLY)
    data = locked(output / "exhibit-spacing", SPACING)
    earlier = selection(output)
    require(priority["source"] == SPACING and not priority["current_periodic_inputs"] and len(earlier) == 13,
            "Earlier comparison required")
    _, opening, statements = fixed(output)
    old = locked(output / "exhibit-alignment", ALIGNMENT)
    timing = locked(output / "primary-windows", WINDOWS)
    pairs = list(frozen())
    rows = []
    for event, fixed_event in zip(earlier, priority["records"], strict=True):
        index = event["i"]
        basis, = event["comparisons"]
        item, = fixed_event["comparisons"]
        require(all(fixed_event[k] == v for k, v in event.items() if k != "comparisons")
                and all(item[k] == v for k, v in basis.items() if k != "values")
                and (item["values"] == basis["values"] if "reasons" not in item else
                     set(item["values"].values()) <= {"same", "different", "unverified"}),
                "Different earlier registration")
        reader, issued = data["records"][index], opening[index]
        match, facts = pairs[index], statements["events"][index]
        former, window = old["records"][index], timing["records"][index]
        require(index == issued["index"] == reader["index"] == former["index"] == window["i"]
                == match["index"] == facts["index"] and event["accession"] == issued["accession"] == window["accession"]
                and event["cik"] == int(issued["cik"]) == int(former["cik"]) == int(window["cik"])
                and former["four"] == window["joint"], "Different accession, index or issuer")
        outcome = contrast(reader["checks"][basis["form"]], item, issued, match, facts, former, window)
        rows.append(dict(i=index, cik=event["cik"], cells=pin(basis), **outcome))
    require(len(rows) == 13 and sum(r["prior_coverage"] for r in rows) == 1, "Changed event overlap")
    return dict(records=rows, sources=[SPACING, EARLY, ALIGNMENT, WINDOWS], trials_run=0, selection_changes=0,
                strategy_input_approved=False, holdout_locked=True, outcomes_examined=False,
                historical_delivery_verified=False)


def report(output=OUTPUT, *, save=False):
    packet = compare(output)
    key = pin(packet)
    require(key == COMPARISON, "Changed retrospective comparison")
    if save:
        path = output / "spacing-alignment" / (key + ".json")
        if not path.is_file():
            write_json(path, packet)
        require(pin(json.loads(path.read_bytes())) == key, "Changed later comparison")
    rows = packet["records"]
    matches = [r for r in rows if r["status"] == "matched"]
    shared = [r for r in matches if r["earlier"] == "verified"]
    return dict(proof=key, events=len(rows), matches=len(matches), same_file=sum(r["same_file"] for r in rows),
                results=Counter(r["status"] for r in rows), overlap=sum(r["prior_coverage"] for r in matches),
                both=len(shared), newly_verified=sum(not r["prior_coverage"] for r in shared),
                by_form=Counter(r["form"] for r in shared),
                values=Counter(v for r in rows for t in r["values"].values() for v in t.values()),
                pairs=Counter(r["earlier"] + "/" + r["status"] for r in rows),
                unequal=Counter(role + "/" + k for r in rows for role, t in r["values"].items()
                                for k, v in t.items() if v == "different"),
                new_joint=sum(r["joint"] and not r["prior_coverage"] for r in shared),
                possible=sum(r["timing"] for r in shared), joint=sum(r["joint"] for r in shared),
                **{k: v for k, v in packet.items() if k not in ("records", "sources")})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
