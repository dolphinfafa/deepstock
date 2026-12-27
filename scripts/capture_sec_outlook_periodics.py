"""Check the four intervening periodic reports on their original dates, before examining any issuer language."""
from __future__ import annotations

import argparse
from datetime import datetime
import json

from scripts.capture_sec_outlook_notices import AREA, CALENDAR, OUTPUT, SAFETY, acquire, inspect_folder
from scripts.report_sec_outlook_notices import PERIODIC, inspect, locked, pin, preserve, require


FILES = AREA / "periodics"
EXPECTED = {
    65: "840391c37b0faaf6cc83d81f44a65c2ed4608d965ff2a0f3fb6dcf3fc57461a4",
    129: "5f11775d9788cf7638a3d80369936440816f91078ecef2cbaae15d40ddf828f6",
    186: "8d1acb810c594bd38d5d0a68983597b3a495208c45faa42bf46eb8aadc4dd1e4",
    188: "2da176711bd41a76cd62f349489777ccf8b5eb701a6206f536955162c14b9ea1",
}


def choose(rows):
    selected = []
    for e in rows:
        for n in e["notices"]:
            r, timing = n["row"], n["timing"]
            if r["form"] not in PERIODIC or timing["label"] != "interior":
                continue
            candidate = {k: r[k] for k in ("cik", "accession", "form", "period", "accepted", "filed")}
            candidate["url"] = n["url"]
            require(r["period"] < e["period"] and r["cik"] == e["cik"]
                    and timing["before_release"] and timing["before_sec"] and not timing["amendment"]
                    and pin(candidate) == EXPECTED.get(e["i"]), "New, late or unrelated report")
            selected.append((e["i"], candidate))
    require([i for i, _ in selected] == list(EXPECTED), "Incomplete prior periodic set")
    return selected


def queue():
    calendar = locked(AREA / "calendar", CALENDAR)
    require(calendar == inspect(), "Changed notice calendar")
    selected = choose(calendar["records"])
    for i, r in selected:
        require(not (OUTPUT / "receipts" / (EXPECTED[i] + ".json")).exists(),
                "Periodic already in main archive")
    return selected


def collect(*, fetch=False, progress=False):
    selected = queue()
    allowed = set(EXPECTED.values())
    held = inspect_folder(FILES, allowed)
    require(held == set(list(EXPECTED.values())[:len(held)]), "Wrong periodic prefix")
    records = []
    for i, row in selected:
        body, ref = acquire(FILES, row, allowed, fetch=fetch and pin(row) not in held)
        require(body and datetime.fromisoformat(ref["observed_at"]) > datetime.fromisoformat(row["accepted"]),
                "Invalid original response")
        records.append(dict(i=i, request=row, receipt=ref))
        if progress:
            print(json.dumps(dict(processed=len(records), total=len(selected))), flush=True)
    require(inspect_folder(FILES, allowed) == allowed, "Missing earlier filing")
    return dict(records=records, calendar=CALENDAR, current_periodic_inputs=False, **SAFETY)


def report(*, fetch=False, save=False, progress=False):
    data = collect(fetch=fetch, progress=progress)
    return dict(proof=preserve(AREA, "earlier-periodics", data, save=save),
                forms=[r["request"]["form"] for r in data["records"]],
                observed=[r["receipt"]["observed_at"] for r in data["records"]], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
