"""Check only the newly paired 8-K displays against statements already public before the event."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json

from deepstock.data.store import DataStore, digest, write_json
from scripts.capture_sec_periodic_pairs import ARCHIVE_CHECKS, OUTPUT, SOURCE, pin, receipt
from scripts.report_sec_attachment_spacing import PROOF_OF_LOSSES, SPACING
from scripts.report_sec_exhibit_only import EVENTS, FORMS, PROOF, require, select
from scripts.report_sec_primary_windows import PRIMARY, locked
from scripts.report_sec_prior_metadata import LOCKS, displayed, eligible, search
from scripts.report_sec_prior_readings import statement_check, verdict


EARLY = "a8db4da79fad2d5b2513c3bf7a12c393214759e8a30ada5ac53ad580d4eb75f4"


def added(before, after, form):
    group = after["changes"][form]
    old, new = before["checks"][form], after["checks"][form]
    require(group in {"neither", "kept", "gained"} and old["paired"] == (group == "kept")
            and new["paired"] == (group != "neither"), "Lost or replaced an original pair")
    if old["paired"]:
        require(all(old[k] == new[k] for k in ("strict", "main", "prior", "end")), "Different original locations")
    if group != "gained":
        return None
    require(after["prior"] in ("no_cells", "verified") and not old["cells"] and new["cells"] >= 4, "Unexpected gain")
    item = displayed(new, form)
    doc = after["documents"][item["version"]]
    for cell in new["main"] + new["prior"]:
        require(doc["cells"].count(cell) == 1 and any(
            t["table"] == cell["table"] and t["status"] == "empty" and cell["row"] in t["rows"]
            for t in doc["tables"]), "Detached signed cell or hidden evidence")
    return dict(form=form, strict=new["strict"], locations=1, **item)


def selection(output):
    old = locked(output / "exhibit-only", PROOF)
    data = locked(output / "exhibit-spacing", SPACING)
    roots = locked(output / "primary-issuers", PRIMARY)
    require(not any(x["periodic_inputs"] for x in (old, data, roots)) and not roots["exhibit_inputs"]
            and data["attribution"] == PROOF_OF_LOSSES and data["source"] == PROOF, "Dependent comparison")
    results = []
    for i, (base, current, root, event) in enumerate(zip(old["events"], data["records"], roots["records"],
                                                       select(SOURCE / EVENTS), strict=True)):
        require(i == base["i"] == current["index"] == root["i"] and current["source"] == pin(base)
                and event["accession"] == base["accession"] == root["accession"]
                and base["acceptance"] == datetime.fromisoformat(event["acceptance_at"]).isoformat()
                and event["cik"] == base["cik"] == root["cik"] and base["primary"] == root["primary"]
                and base["documents"].keys() == root["links"].keys() == current["documents"].keys(),
                "Wrong original, issuer or time")
        pairs = []
        for form in FORMS:
            item = added(base, current, form)
            if item:
                link = root["links"][item["version"]]
                pairs.append(dict(item, visible=link["direct"] and link["visible"] and root["item"] == [True, True]))
        if pairs:
            results.append(dict(i=i, cik=int(root["cik"]), single=root["single"], accession=event["accession"],
                                prior=current["prior"], acceptance=base["acceptance"], comparisons=pairs))
    require(len(data["records"]) == 200 and len(results) == 13 and all(len(r["comparisons"]) == 1 for r in results)
            and [(r["i"], r["comparisons"][0]["form"]) for r in results if r["prior"] == "verified"] == [(1, "10-K")]
            and all(r["comparisons"][0]["form"] == "10-Q" for r in results if r["prior"] == "no_cells"),
            "Wrong supplementary population")
    return results


def examine(item, event, rows, mode, output, store, files):
    accepted = datetime.fromisoformat(event["acceptance"])
    issuer = event["cik"]
    matches = search(issuer, item["form"], item["end"], accepted, rows, mode)
    if matches["status"] != "unique":
        return dict(item, metadata=matches, status=matches["status"])
    source, = matches["originals"]
    instant = datetime.fromisoformat(source["accepted"])
    require(eligible(instant, date.fromisoformat(source["filed"]), accepted)
            and source["form"] == item["form"] and source["period"] == item["end"]
            and source["cik"] == issuer and not matches["amendments"], "Unconfirmed pre-event statement")
    key = pin(source)
    if not (output / "receipts" / (key + ".json")).is_file():
        return dict(item, metadata=matches, key=key, status="unavailable")
    if key not in files:
        body, evidence = receipt(output, store, source)
        require(datetime.fromisoformat(evidence["observed_at"]) > instant, "Wrong earlier observation")
        files[key] = dict(statement_check(body, source), original=pin(evidence))
    return dict(item, metadata=matches, key=key, **verdict(item, event["single"], files[key]))


def inspect(output):
    events = selection(output)
    calibration = SOURCE / "calibration.json"
    require(digest(calibration) == ARCHIVE_CHECKS[calibration.name], "Wrong calendar")
    mode = json.loads(calibration.read_bytes())["mode"]
    store, files = DataStore(output), {}
    for event in events:
        path = SOURCE / "submissions" / (str(event["cik"]) + ".json")
        data = json.loads(path.read_bytes())
        require(int(data["cik"]) == event["cik"], "Wrong earlier metadata")
        event["archive"] = digest(path)
        event["comparisons"] = [examine(item, event, data["rows"], mode, output, store, files)
                                for item in event["comparisons"]]
    return dict(records=events, files=files, source=SPACING, primary=PRIMARY, policy=ARCHIVE_CHECKS[calibration.name],
                outcomes_examined=False, **LOCKS)


def report(output=OUTPUT, *, save=False):
    packet = inspect(output)
    key = pin(packet)
    require(key == EARLY, "Changed earlier-only readings")
    if save:
        path = output / "spacing-earlier" / (key + ".json")
        if not path.is_file():
            write_json(path, packet)
        require(pin(json.loads(path.read_bytes())) == key, "Different historical comparison")
    records = packet["records"]
    terms = [v for r in records for v in r["comparisons"]]
    checked = [v for v in terms if "reasons" in v]
    require(all(set(v["values"].values()) <= {"same", "different", "unverified"} for v in checked),
            "Mixed observed and evaluated values")
    return dict(proof=key, events=len(records), issuers=len({r["cik"] for r in records}), pairs=len(terms),
                overlap=sum(r["prior"] == "verified" for r in records), files=len(packet["files"]),
                forms=Counter(v["form"] for v in terms),
                visible=sum(v["visible"] for v in terms), single=sum(r["single"] for r in records),
                metadata=Counter(v["metadata"]["status"] for v in terms), results=Counter(v["status"] for v in terms),
                reasons=Counter(x for v in terms for x in v.get("reasons", [])),
                values=Counter(x for v in checked for x in v["values"].values()),
                confirmed_new=sum(v["status"] == "verified" for r in records if r["prior"] == "no_cells"
                                  for v in r["comparisons"]),
                confirmed=sum(any(v["status"] == "verified" for v in r["comparisons"]) for r in records),
                **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
