"""Retain all five distinct visible Exhibit 99.1 documents within the interior SEC notice set."""
from __future__ import annotations

import argparse
import json

from scripts.build_sec_event_history import document_url
from scripts.capture_sec_outlook_notices import AREA, CALENDAR, SAFETY, collect, locked, pin, preserve, require
from scripts.capture_sec_prior_releases import retrieve


ORIGINAL = "d71b90b19f658b8908e7228ff68cc49f253c4050e8bf27c9d6031f5cb7c12f67"
DEST = AREA / "exhibits"
TARGETS = {
    2: "a03132024form8-kex991.htm",
    3: "a04022024form8-kexhibit991.htm",
    7: "d853985dex991.htm",
    8: "d132797dex991.htm",
    10: "exh991pressrelease-x51624.htm",
}
ENDPOINT = "outlook-notice-exhibit"


def choose(notices):
    require(len(notices) == 17, "Missing interior primary")
    rows = []
    for j, notice in enumerate(notices):
        row = notice["request"]
        refs = [h for h, text, shown in notice["links"] if shown and "991" in h.lower()]
        require(set(refs) == ({TARGETS[j]} if j in TARGETS else set()) and row["url"] == notice["receipt"]["url"],
                "Different supplemental attachment")
        if not refs:
            continue
        name = TARGETS[j]
        url = document_url(row["cik"], row["accession"], name)
        require(url.rsplit("/", 1)[0] == row["url"].rsplit("/", 1)[0]
                and url != row["url"], "Outside the original SEC archive")
        rows.append(dict(i=row["i"], index=j, cik=row["cik"], name=name, accession=row["accession"],
                         accepted=row["accepted"], filed=row["filed"], url=url, links=len(refs), primary=pin(notice)))
    require(len({r["url"] for r in rows}) == len(TARGETS) == 5 and sum(r["links"] for r in rows) == 10,
            "Unrecognized attachment count")
    return rows


def queue():
    saved = locked(AREA / "originals", ORIGINAL)
    require(saved == collect() and saved["calendar"] == CALENDAR, "Different interior primaries")
    return choose(saved["records"])


PLAN = "d2f8d0e9d4bb016df093a40f4ac6dc373d8e6fe15ce7f0c132e6106d2a2a0997"


def copies(*, fetch=False, progress=False):
    rows = queue()
    require(pin(rows) == PLAN, "Different registered attachments")
    return retrieve(rows, DEST, ENDPOINT, "outlook-notices", fetch=fetch, progress=progress)


def report(*, fetch=False, save=False, progress=False):
    records = [r for html, r in copies(fetch=fetch, progress=progress)]
    require(len({r["receipt"]["evidence"] for r in records}) == len(TARGETS), "Repeated receipt")
    data = dict(source=ORIGINAL, plan=PLAN, records=records, **SAFETY)
    return dict(proof=preserve(AREA, "attachments", data, save=save), exhibits=len(records),
                observed=[r["observed"] for r in records], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
