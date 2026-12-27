"""Match SEC attachment pairs to pre-event original filing metadata without reading current periodic reports."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta
import json

from deepstock.data.store import digest, write_json
from deepstock.strategies.us.sec_events import history, sessions
from scripts.capture_sec_periodic_pairs import ARCHIVE_CHECKS, OUTPUT, SOURCE, document_url, pin
from scripts.report_sec_exhibit_only import FORMS, KINDS, PROOF
from scripts.report_sec_primary_windows import PRIMARY, locked
from scripts.report_sec_repeated_exhibits import REPEATS
from scripts.report_sec_source_pilot import EVENTS, LAG, require, select

EARLIER = "73e58f2ba5d60c2eee5ab99f90ba3d9cef86809c4e75de12a56cbd1c6fdb924f"
LOCKS = dict(historical_delivery_verified=False, strategy_input_approved=False, trials_run=0,
             current_periodic_inputs=False, holdout_locked=True, selection_changes=0)


def eligible(accepted, filed, event):
    require(accepted.utcoffset() == event.utcoffset() == timedelta(0)
            and accepted.astimezone(sessions.NEW_YORK).date() <= filed, "Different SEC clock or filing date")
    return filed < event.astimezone(sessions.NEW_YORK).date() and accepted + LAG < event


def search(issuer, form, target, event, rows, mode):
    """Retain all pre-event originals and amendments. A missing original remains missing."""
    require(form in FORMS and event.astimezone(sessions.NEW_YORK).year == 2024, "Unsupported event")
    filings = {}
    for row in rows:
        filed = row["filing_date"]
        if not "2022-01-01" <= filed <= "2024-12-31" or row["form"] not in (form, form + "/A"):
            continue
        if row["report_date"] != target:
            continue
        instant = history.bulk_acceptance_to_utc(row["acceptance_bulk"], mode)
        if not eligible(instant, date.fromisoformat(filed), event):
            continue
        key = row["accession"]
        require(int(row["cik"]) == issuer and history.ACCESSION.fullmatch(key) and key not in filings
                and date.fromisoformat(target) < instant.astimezone(sessions.NEW_YORK).date(),
                "Conflicting filing metadata")
        filings[key] = dict(cik=issuer, accession=key, form=row["form"], period=target,
                            accepted=instant.isoformat(), filed=filed,
                            url=document_url(issuer, key, row["primary_document"]))
    originals = [v for _, v in sorted(filings.items()) if v["form"] == form]
    amendments = [v for _, v in sorted(filings.items()) if v["form"] != form]
    status = ("missing" if not originals else "multiple" if len(originals) != 1 else
              "amended" if amendments else "unique")
    return dict(originals=originals, amendments=amendments, status=status)


def displayed(pair, form):
    now, old = pair["main"], pair["prior"]
    versions = {cell["version"] for cell in now + old}
    for terms in (now, old):
        require(len(terms) == len(KINDS) and {t["kind"] for t in terms} == set(KINDS)
                and {t["form"] for t in terms} == {form} and len({t["end"] for t in terms}) == 1,
                "Mixed display periods")
    last, end = now[0]["end"], old[0]["end"]
    require(len(versions) == 1 and 350 <= (date.fromisoformat(last) - date.fromisoformat(end)).days <= 380,
            "Unverified comparison year")
    return dict(version=next(iter(versions)), latest=last, end=end, values={c["kind"]: c["amount"] for c in old})


def descriptions(before, repetition, root):
    out = []
    for form in FORMS:
        reading, extra = before[form], repetition[form]
        if reading["paired"]:
            group, locations, strict = "original", [reading], reading["strict"]
            require(extra["status"] == "single", "Changed original exhibit")
        elif extra["status"] == "multiple":
            group, locations, strict = "repeat", extra["checks"], extra["strict"]
        else:
            continue
        results = [displayed(location, form) for location in locations]
        require(results and all(x == results[0] for x in results), "Different repeated prior evidence")
        detail = results[0]
        link = root["links"][detail["version"]]
        out.append(dict(group=group, form=form, strict=strict, locations=len(results), **detail,
                        visible=link["direct"] and link["visible"] and root["item"] == [True, True]))
    return out


def measure(output, source):
    first = locked(output / "exhibit-only", PROOF)
    names = locked(output / "primary-issuers", PRIMARY)
    repeats = locked(output / "exhibit-repeats", REPEATS)
    require(all(not x["periodic_inputs"] for x in (first, names, repeats)) and not names["exhibit_inputs"]
            and repeats["original"] == PROOF, "Dependent original evidence")
    calibration = source / "calibration.json"
    require(digest(calibration) == ARCHIVE_CHECKS[calibration.name], "Changed event timestamps")
    mode = json.loads(calibration.read_bytes())["mode"]
    records = []
    events = zip(select(source / EVENTS), first["events"], names["records"], repeats["events"], strict=True)
    for i, (event, sample, root, extra) in enumerate(events):
        stamp = datetime.fromisoformat(sample["acceptance"])
        issuer = int(event["cik"])
        require(i == sample["i"] == root["i"] == extra["i"] and event["accession"] == sample["accession"]
                == root["accession"] and event["cik"] == sample["cik"] == root["cik"]
                and stamp == datetime.fromisoformat(event["acceptance_at"]) and sample["primary"] == root["primary"]
                and sample["documents"].keys() == root["links"].keys(), "Changed issuer or exhibit")
        entries = descriptions(sample["checks"], extra["forms"], root)
        if entries:
            archive = json.loads((source / "submissions" / f"{issuer}.json").read_bytes())
            require(int(archive["cik"]) == issuer, "Wrong local submissions issuer")
        comparisons = []
        for item in entries:
            found = search(issuer, item["form"], item["end"], stamp, archive["rows"], mode)
            held = False
            if found["status"] == "unique":
                key = pin(found["originals"][0])
                held = (output / "receipts" / (key + ".json")).is_file()
            comparisons.append(dict(**item, **found, retained=held))
        records.append(dict(i=i, cik=issuer, single=root["single"], accession=root["accession"],
                            acceptance=sample["acceptance"], comparisons=comparisons))
    require(len(records) == 200 and len({r["cik"] for r in records}) == 174
            and len([r for r in records if any(v["group"] == "original" for v in r["comparisons"])]) == 44,
            "Different attachment population")
    return dict(records=records, inputs=[PROOF, PRIMARY, REPEATS, ARCHIVE_CHECKS[calibration.name]], **LOCKS)


def summary(packet):
    groups = {}
    for label in (*FORMS, "repeat"):
        pairs = [dict(x, i=r["i"], single=r["single"]) for r in packet["records"] for x in r["comparisons"]
                 if (x["form"] if x["group"] == "original" else "repeat") == label]
        groups[label] = dict(pairs=len(pairs), statuses=Counter(r["status"] for r in pairs),
                             held=sum(v["retained"] for v in pairs), single=sum(v["single"] for v in pairs),
                             amended=sum(bool(v["amendments"]) for v in pairs))
    require([g["pairs"] for g in groups.values()] == [43, 14, 1], "Wrong prior search")
    return dict(proof=pin(packet), groups=groups, **LOCKS)


def report(output=OUTPUT, source=SOURCE, *, save=False):
    packet = measure(output, source)
    result = summary(packet)
    require(result["proof"] == EARLIER, "Different eligible pre-event inventory")
    if save:
        path = output / "exhibit-earlier" / (result["proof"] + ".json")
        if not path.exists():
            write_json(path, packet)
        require(json.loads(path.read_bytes()) == packet, "Changed earlier metadata")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
