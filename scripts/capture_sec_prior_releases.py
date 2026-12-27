"""Read only the earlier public earnings release linked from each of the eight registered current reports."""
from __future__ import annotations

import argparse
from datetime import datetime
import gzip
import json

from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.build_sec_event_history import document_url
from scripts.capture_sec_intervening_exhibits import get, version
from scripts.capture_sec_prior_outlook import FOLDER, SAFETY, collect, locked, pin, preserve, require
from scripts.report_sec_prior_outlook_calendar import CASES


PRIMARY = "1bfd7acd907784bb162e76d6301472929d34b2c30f226f8cfdc19a1762c0aed1"
ENDPOINT = "prior-results-release"
RELEASES = FOLDER / "releases"
NAMES = (
    "q423_earningsrelease.htm",
    "exhibit991-pressreleasedat.htm",
    "ex_631742.htm",
    "cbre-20240503x8kexx991.htm",
    "jfy2024q2earningsrelease.htm",
    "ex991q124-earningsrelease.htm",
    "crwd-20240828xex991.htm",
    "a8-kex991q3202406292024.htm",
)


def choose(rows):
    chosen = []
    for index, name, row in zip(CASES, NAMES, rows, strict=True):
        target = row["request"]
        links = [h for h, text, visible in row["links"] if visible]
        require(index == target["i"] and set(links) == {name} and row["receipt"]["url"] == target["url"],
                "Different earlier filing or another visible release")
        url = document_url(target["cik"], target["accession"], name)
        require(url.rsplit("/", 1)[0] == target["url"].rsplit("/", 1)[0]
                and url != target["url"], "Different earlier exhibit location")
        chosen.append(dict(i=index, cik=target["cik"], name=name, accession=target["accession"],
                           accepted=target["accepted"], filed=target["filed"], url=url, links=len(links),
                           primary=pin(row)))
    require(len({r["url"] for r in chosen}) == len(CASES), "Reused release")
    return chosen


def queue():
    prior = locked(FOLDER / "originals", PRIMARY)
    require(prior == collect(), "Earlier results filing changed")
    return choose(prior["records"])


PLAN = "55677f81fbd19b1f4c1a581a1f925def3774d833aaf6e5864baf7a145f8c601a"


def copies(*, fetch=False, progress=False):
    rows = queue()
    require(pin(rows) == PLAN, "Changed earlier release requests")
    return retrieve(rows, RELEASES, ENDPOINT, "prior-results", fetch=fetch, progress=progress)


def retrieve(rows, folder, endpoint, label, *, fetch, progress):
    require(len({pin(r) for r in rows}) == len(rows) and rows, "Invalid exhibit request set")
    names = [pin(r) + ".json.gz" for r in rows]

    def visit():
        held = {p.name for p in folder.glob("*.json.gz")}
        require(held == set(names[:len(held)]) and not any(folder.glob("*.part")), "Invalid receipt prefix")
        result = []
        for name, row in zip(names, rows, strict=True):
            if name not in held:
                require(fetch, "No release on the original host")
                get(folder, row, expected=endpoint)
            path = folder / name
            html, receipt = version(folder, row, expected=endpoint)
            meta = json.loads(gzip.decompress(path.read_bytes()))
            stamp = meta["data"]["observed_at"]
            require(datetime.fromisoformat(stamp).utcoffset() is not None and pin(meta) == receipt["evidence"],
                    "Changed response or missing delivery timestamp")
            result.append((html, dict(request=row, receipt=receipt, observed=stamp)))
            if progress:
                print(json.dumps(dict(captured=len(result), total=len(rows))), flush=True)
        return result

    if fetch:
        with _command_lock(folder, label) as exclusive:
            require(exclusive, "Active release collection")
            return visit()
    return visit()


def report(*, fetch=False, save=False, progress=False):
    records = [r for html, r in copies(fetch=fetch, progress=progress)]
    require(len({r["receipt"]["evidence"] for r in records}) == len(CASES), "Duplicate release receipt")
    packet = dict(source=PRIMARY, plan=PLAN, records=records, **SAFETY)
    return dict(proof=preserve(FOLDER, "evidence", packet, save=save), releases=len(records),
                observed=[r["observed"] for r in records], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
