"""Compare the fixed supplementary exhibit positions to original statements public before the event only."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json

from deepstock.data.store import DataStore, digest
from scripts.capture_sec_periodic_pairs import ARCHIVE_CHECKS, OUTPUT, SOURCE, pin
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_exhibit_only import EVENTS, FORMS, PROOF as EXHIBITS, require, select
from scripts.report_sec_primary_windows import PRIMARY, locked
from scripts.report_sec_prior_metadata import EARLIER, LOCKS, displayed
from scripts.report_sec_rejected_markup import PROOF
from scripts.report_sec_spacing_earlier import EARLY, examine


EARLY_MARKUP = "2dc87f7be9d1b2ac4d7df1241880c75d38d94ac0688324e8437861ddb6ebcf00"


def proposed(item, form, base, root):
    original = base["checks"][form]
    require(original["current"] == "reader" and not original["paired"] and pin(original) == item["original"]
            and original["main"] == item["main"] and item["end"] == original["end"]
            and item["paired"] == (item["result"] == "confirmed"), "Changed original rejection")
    if not item["paired"]:
        return None
    require(item["current"] == item["earlier"] == "verified" and item["prior_eligible"] == "located"
            and item["current_check"] == original["current_check"] == ["markup", "markup"]
            and not item["strict"] and item["positions_unchanged"]
            and item["evidence"]["layout"] in ("width_row", "percentage"), "Unsupported second reading")
    terms = displayed(item, form)
    require(terms["version"] == item["version"] and terms["latest"] == item["end"]
            and all(c["table"] == item["table"] for c in item["main"] + item["prior"]),
            "Mixed attachments, tables or periods")
    link = root["links"][terms["version"]]
    return dict(form=form, strict=False, locations=1, **terms, evidence=pin(item),
                visible=link["direct"] and link["visible"] and root["item"] == [True, True])


def selection(output):
    data = locked(output / "markup-review", PROOF)
    old = locked(output / "exhibit-only", EXHIBITS)
    roots = locked(output / "primary-issuers", PRIMARY)
    registered = locked(output / "exhibit-earlier", EARLIER)
    extra = locked(output / "spacing-earlier", EARLY)
    require(not any(v["periodic_inputs"] for v in (data, old, roots)) and not roots["exhibit_inputs"]
            and not any(v["current_periodic_inputs"] for v in (registered, extra))
            and data["sources"][0] == EXHIBITS, "Wrong source type")
    spacing = {r["i"]: [c["form"] for c in r["comparisons"]] for r in extra["records"]}
    marked = {r["i"]: r for r in data["records"]}
    results = []
    for i, (event, base, root, former) in enumerate(zip(select(SOURCE / EVENTS), old["events"],
                                                       roots["records"], registered["records"], strict=True)):
        require(i == base["i"] == root["i"] == former["i"]
                and base["accession"] == event["accession"] == root["accession"] == former["accession"]
                and base["acceptance"] == datetime.fromisoformat(event["acceptance_at"]).isoformat()
                == former["acceptance"] and event["cik"] == base["cik"] == root["cik"]
                and int(event["cik"]) == former["cik"] and base["primary"] == root["primary"]
                and base["documents"].keys() == root["links"].keys(), "Unconfirmed issuer, filing or time")
        rejected = {k for k in FORMS if base["checks"][k]["current"] == "reader"}
        if not rejected:
            require(i not in marked, "Added untested event")
            continue
        row = marked.pop(i)
        require(row["source"] == pin(base) and row["cik"] == event["cik"] and row["accession"] == event["accession"]
                and row["primary"] == root["primary"] and row["acceptance"] == base["acceptance"]
                and row["checks"].keys() == rejected, "Changed rejected cells")
        prior = [v["form"] for v in former["comparisons"]] + spacing.get(i, [])
        comparisons = []
        for form, item in sorted(row["checks"].items()):
            term = proposed(item, form, base, root)
            if term:
                require(form not in prior, "Repeated earlier term")
                comparisons.append(term)
        if comparisons:
            results.append(dict(i=i, cik=former["cik"], accession=event["accession"], single=root["single"],
                                acceptance=base["acceptance"], previous=sorted(prior), comparisons=comparisons))
    require(not marked and len(data["records"]) == 15 and len(results) == 6
            and sum(len(r["comparisons"]) for r in results) == 9, "Different supplementary coverage")
    return results


def inspect(output):
    events = selection(output)
    calibration = SOURCE / "calibration.json"
    require(digest(calibration) == ARCHIVE_CHECKS[calibration.name], "Wrong calendar")
    mode = json.loads(calibration.read_bytes())["mode"]
    store, files = DataStore(output), {}
    for event in events:
        path = SOURCE / "submissions" / (str(event["cik"]) + ".json")
        archive = json.loads(path.read_bytes())
        require(int(archive["cik"]) == event["cik"], "Wrong filing archive")
        event["archive"] = digest(path)
        event["comparisons"] = [examine(t, event, archive["rows"], mode, output, store, files)
                                for t in event["comparisons"]]
    return dict(records=events, files=files, sources=[PROOF, EXHIBITS, PRIMARY, EARLIER, EARLY],
                policy=ARCHIVE_CHECKS[calibration.name], outcomes_examined=False, **LOCKS)


def summarize(packet):
    groups = packet["records"]
    terms = [t for r in groups for t in r["comparisons"]]
    matched = [r for r in groups if any(t["status"] == "verified" for t in r["comparisons"])]
    return dict(events=len(groups), issuers=len({r["cik"] for r in groups}), pairs=len(terms),
                forms=Counter(t["form"] for t in terms), overlap=sum(bool(e["previous"]) for e in groups),
                files=len(packet["files"]), visible=sum(t["visible"] for t in terms),
                single=sum(e["single"] for e in groups), metadata=Counter(t["metadata"]["status"] for t in terms),
                results=Counter(t["form"] + "/" + t["status"] for t in terms),
                reasons=Counter(r for t in terms for r in t.get("reasons", [])),
                values=Counter(v for t in terms if "reasons" in t for v in t["values"].values()),
                matched=len(matched), separate=sum(not r["previous"] for r in matched))


def report(output=OUTPUT, *, save=False):
    packet = inspect(output)
    require(pin(packet) == EARLY_MARKUP, "Changed earlier statements or supplementary coverage")
    return dict(proof=preserve(output, "markup-earlier", packet, save=save), **summarize(packet), **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
