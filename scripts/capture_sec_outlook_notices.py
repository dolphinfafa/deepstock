"""Use six retained SEC primaries and at most eleven missing originals within the eight fixed windows."""
from __future__ import annotations

import argparse
from datetime import datetime
import gzip
import json

from deepstock.data.store import DataStore, ROOT
from deepstock.strategies.us.sec_events import rules
from scripts.capture_sec_intervening import links
from scripts.capture_sec_periodic_pairs import verified
from scripts.capture_sec_spacing_supplement import acquire, inspect_folder
from scripts.report_sec_departure_context import check_identity
from scripts.report_sec_other_exhibits import PILOT
from scripts.report_sec_outlook_notices import (
    AREA, CASES, NOTICE, OUTPUT, SAFETY, SOURCE, inspect, locked, pin, preserve, require,
)


CALENDAR = "50d66641d8797e57283b1fb7f48e583989e4bd1552049938973aebecb8e99bf2"
FILES = AREA / "primaries"
HELD = {
    "0000050863-24-000033", "0000050863-24-000036", "0001193125-24-175963",
    "0000052988-24-000038", "0000052988-24-000045", "0001140361-24-038601",
}


def choose(rows):
    require(tuple(r["i"] for r in rows) == CASES, "Different eight issuers")
    selected = []
    for entry in rows:
        for notice in entry["notices"]:
            row = notice["row"]
            if row["form"] not in NOTICE or notice["timing"]["label"] != "interior":
                continue
            acc = row["accession"]
            require(row["cik"] == entry["cik"] and notice["timing"]["before_sec"]
                    and notice["timing"]["before_release"] and acc not in (entry["prior"]["accession"],
                    entry["event"]["accession"]), "Outside the two decision clocks")
            selected.append(dict(i=entry["i"], cik=entry["cik"], accession=acc, form=row["form"], filed=row["filed"],
                                 accepted=row["accepted"], url=notice["url"]))
    require(len(selected) == len({r["accession"] for r in selected}) == len({r["url"] for r in selected}) == 17
            and HELD <= {r["accession"] for r in selected}, "Unknown current-report queue")
    return selected


def earlier(row, store):
    acc, url = row["accession"], row["url"]
    path = SOURCE / "documents" / acc[:10] / (acc + ".json.gz")
    require(acc in HELD and path.is_file() and row["form"] == "8-K", "Missing prior archive")
    saved = json.loads(gzip.decompress(path.read_bytes()))
    check_identity(SOURCE, dict(row, filing_date=row["filed"], primary_document=url.rsplit("/", 1)[1]), saved)
    body, ref = verified(store, url, saved["capture_version"])
    require(saved["url"] == url and rules.html_to_text(body) == saved["text"]
            and datetime.fromisoformat(ref["observed_at"]) == datetime.fromisoformat(saved["observed_at"]),
            "Different retained SEC response")
    return body, ref


def queue():
    schedule = locked(AREA / "calendar", CALENDAR)
    require(inspect() == schedule, "Stale prior windows")
    selected = choose(schedule["records"])
    for row in selected:
        acc = row["accession"]
        in_archive = any((d / acc[:10] / (acc + ".json.gz")).exists()
                         for d in SOURCE.glob("documents*") if d.is_dir())
        same = {k: v for k, v in row.items() if k != "i"}
        require((acc in HELD) == in_archive and not (PILOT / "receipts" / (acc + ".json")).exists()
                and not (OUTPUT / "receipts" / (pin(same) + ".json")).exists(), "Existing capture outside this plan")
    return selected


def collect(*, fetch=False, progress=False):
    selected = queue()
    keys = [pin(v) for v in selected if v["accession"] not in HELD]
    allowed = set(keys)
    present = inspect_folder(FILES, allowed)
    require(len(allowed) == 11 and present == set(keys[:len(present)]), "Unexpected primaries or missing prefix")
    store = DataStore(ROOT)
    before = {r["accession"]: earlier(r, store) for r in selected if r["accession"] in HELD}
    records = []
    for r in selected:
        acc = r["accession"]
        if acc in before:
            html, ref = before[acc]
        else:
            html, ref = acquire(FILES, r, allowed, fetch=fetch and pin(r) not in present)
        require(datetime.fromisoformat(ref["observed_at"]) > datetime.fromisoformat(r["accepted"]),
                "Public time mixed with local receipt")
        records.append(dict(request=r, receipt=ref, retained=acc in before, links=links(html)))
        if progress:
            print(json.dumps(dict(processed=len(records), total=len(selected))), flush=True)
    require(inspect_folder(FILES, allowed) == allowed and len({r["receipt"]["version"] for r in records}) == 17,
            "Incomplete intervening filing set")
    return dict(calendar=CALENDAR, records=records, **SAFETY)


def report(*, fetch=False, save=False, progress=False):
    data = collect(fetch=fetch, progress=progress)
    return dict(proof=preserve(AREA, "originals", data, save=save), total=len(data["records"]), retained=len(HELD),
                visible=[sum(bool(v[2]) for v in r["links"]) for r in data["records"]], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
