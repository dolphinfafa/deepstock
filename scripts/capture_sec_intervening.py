"""Bind the four intervening Item 2.02 filings of Discover using the existing offline submission history."""
from __future__ import annotations

import argparse
from datetime import datetime
import json

from deepstock.data.store import digest
from deepstock.strategies.us.sec_events import history
from scripts.build_sec_event_history import document_url
from scripts.capture_sec_spacing_supplement import (
    ARCHIVE, CIK, LOCKS, ORIGINAL, OUTPUT, SOURCE, SUPPLEMENT, acquire, earlier, inspect_folder, locked, pin,
    preserve, require,
)
from scripts.report_sec_eps_comparisons import shown
from scripts.report_sec_exhibit_only import EVENTS, select


SCHEDULE = "b26456c4a167cc0b6c705f1921e99cebb69f26746e04591ccc3451c8cd4e400a"
AREA = SUPPLEMENT / "between"
ORDER = ["0001393612-23-000028", "0001393612-23-000037", "0001393612-23-000047", "0001393612-24-000004"]
DAYS = ["2023-04-19", "2023-07-19", "2023-10-18", "2024-01-17"]


def sequence(items, mode, last):
    results = []
    for row in items:
        if row["form"] != "8-K" or not "2023-03-31" < row["filing_date"] < last[:10]:
            continue
        if "2.02" not in {v.strip() for v in row["items_raw"].split(",")}:
            continue
        stamp = history.bulk_acceptance_to_utc(row["acceptance_bulk"], mode)
        key = row["accession"]
        require(int(row["cik"]) == CIK and key in ORDER and stamp.isoformat() < last
                and row["filing_date"] == row["report_date"] == DAYS[ORDER.index(key)],
                "Unregistered issuer, date or results notice")
        results.append(dict(cik=CIK, accession=key, form=row["form"], filed=row["filing_date"],
                            url=document_url(CIK, key, row["primary_document"]), accepted=stamp.isoformat()))
    results.sort(key=lambda r: r["accepted"])
    require([v["accession"] for v in results] == ORDER, "Changed earlier results population")
    return results


def queue():
    frozen = locked(SUPPLEMENT / "earlier", ORIGINAL)
    event, _, _ = earlier()
    require(pin(event) == frozen["event"] and frozen["comparison"]["status"] == "different",
            "Wrong original comparison")
    path = SOURCE / "submissions" / f"{CIK}.json"
    require(digest(path) == ARCHIVE, "Different submission history")
    mode = json.loads((SOURCE / "calibration.json").read_bytes())["mode"]
    rows = sequence(json.loads(path.read_bytes())["rows"], mode, event["acceptance"])
    existing = {e["accession"] for e in select(SOURCE / EVENTS)}
    for v in rows:
        acc = v["accession"]
        require(acc not in existing and not (OUTPUT / "receipts" / (pin(v) + ".json")).exists()
                and all(not (d / acc[:10] / (acc + ".json.gz")).exists()
                        for d in SOURCE.glob("documents*") if d.is_dir()), "Original already held")
    return rows


def links(html):
    from lxml import etree

    doc = etree.HTML(html.encode("utf-8"), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
    out = []
    for link in doc.iter("a"):
        dest = link.get("href", "")
        if not dest or dest.startswith("#"):
            continue
        name = " ".join("".join(link.itertext()).split())
        out.append([dest, name, shown(link)])
    return out


def collect(*, fetch=False):
    rows = queue()
    require(pin(rows) == SCHEDULE, "Unknown results plan")
    allowed = [pin(v) for v in rows]
    require(inspect_folder(AREA, set(allowed)) in [set(allowed[:n]) for n in range(5)],
            "Gap in the notice receipts")
    records = []
    for row in rows:
        html, ref = acquire(AREA, row, set(allowed), fetch=fetch)
        require(datetime.fromisoformat(ref["observed_at"]) > datetime.fromisoformat(row["accepted"]),
                "Prior public observation time")
        records.append(dict(source=row, receipt=ref, links=links(html)))
    require(inspect_folder(AREA, set(allowed)) == set(allowed), "Missing notice receipts")
    return dict(records=records, scope=SCHEDULE, original=ORIGINAL, outcomes_examined=False, **LOCKS)


BINDING = "6abf8cc2a2dbd5510ce9f441d10e6c4412444e32c19e05c25892b37f2e6cf7bb"
NAMES = ["dfs20230331ex992.htm", "dfs20230630ex992.htm", "dfs20230930ex992.htm", "dfs20231231ex992.htm"]


def supplemental(rows):
    targets = []
    for name, record in zip(NAMES, rows, strict=True):
        choices = [v for v in record["links"] if v[1] == "99.2" or v[0].lower() == name]
        require(choices == [[name, "99.2", True]] and len(record["links"]) == 3, "Unverified attachment")
        row = record["source"]
        url = document_url(CIK, row["accession"], name)
        targets.append(dict(primary=pin(record["receipt"]), accepted=row["accepted"],
                            accession=row["accession"], url=url))
    return targets


def report(*, fetch=False, save=False):
    packet = collect(fetch=fetch)
    require(pin(packet) == BINDING, "Changed original results disclosures")
    targets = supplemental(packet["records"])
    return dict(proof=preserve(AREA, "notices", packet, save=save), exhibits=pin(targets),
                records=len(targets), outcomes_examined=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
