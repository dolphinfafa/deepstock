"""Read surviving original reports on their respective hosts, before testing historical fields."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_prior_fields import document
from scripts.cn_prior_text import cached
from scripts.cn_public_reports import resolve
from scripts.cn_sign_tables import readings
from scripts.report_cn_dated_repairs import load
from scripts.report_cn_sign_files import (
    DIGEST, FOLDER, INVENTORY, ORIGINALS, SAFETY, day, persist, pin, require,
)
from scripts.report_cn_unshared_geometry import describe, physical
from scripts.report_cn_unshared_pages import common, lookup

SAMPLE = "30513b4de3ba7565cc53baa78c828bfd56c63bdc9c1f4f17129583cb028cb3d8"
LIBRARIES = ("pdfium", "pypdf")
NATIVE = ("texts", "comparative", "annual", "signs52")
DEFAULT = Path("artifacts/research")


def stores(base):
    return sorted(d.parent for pattern in ("cn-*/pdf", "cn-*/*/pdf") for d in base.glob(pattern) if d.is_dir())


def validate(host, files):
    require(host in ORIGINALS and pin(files) == ORIGINALS[host], "Wrong file selection")
    for path, (code, period, publication, sha) in files.items():
        require(len(code) == 6 and code.isdigit() and day(period) < day(publication) and DIGEST.fullmatch(sha)
                and path[10:20].replace("-", "") == publication, "Different issuer, date or period")
    return dict(host=host, selection=SAMPLE, files=files, **SAFETY)


def dispatch(base, *, save=False):
    """Split on the research server. Only public report metadata can leave it."""
    archive = base / FOLDER
    docs = load(archive / "selection", SAMPLE)["documents"]
    require(pin(docs) == INVENTORY, "Changed public filing manifest")
    paths = stores(base)
    by_host = {host: {} for host in ORIGINALS}
    for path, record in docs.items():
        local = resolve(path, paths)
        if local:
            require(local[1] == record[3], "Different public file on server")
        by_host["server" if local else "quantitative"][path] = record
    result = {}
    for host, targets in by_host.items():
        request = validate(host, targets)
        if save:
            persist(archive / "requests", request)
        result[host] = pin(request)
    return dict(requests=result, **SAFETY)


def obtain(base, host):
    archive = base / FOLDER / "requests"
    paths = list(archive.glob("*.json.gz"))
    requests = []
    for file in sorted(paths):
        value = load(archive, file.name[:-8])
        if value["host"] == host:
            requests.append(value)
    require(len(requests) == 1 and requests[0] == validate(host, requests[0]["files"]), "Request unavailable")
    return requests[0]


def inspect(data, tag, code, period, path, paths, folder, *, refresh=False):
    source = data["source"]
    paper = document(data, code, period, tag)
    require(paper["complete"], "An incomplete native extraction cannot be promoted")
    scope = common(*(lookup(data["pages"][engine]) for engine in LIBRARIES))
    record = dict(shared=scope["shared"], pages=scope["pages"], complete=True,
                  length=paper["pages"], source=source, legacy=False)
    points = physical(path, record, paths, folder, refresh=refresh)
    coords = describe(record, points)
    table = readings(points, period)
    # Match positions and signed fields, never a search by a provider amount.
    return dict(source=source, text=tag, extraction=pin(paper), pages=paper["pages"], scope=pin(scope),
                positions=pin(coords), scheduled=scope["pages"], status=paper["status"], name=paper["name"],
                native=paper["common"], disputes=paper["conflict"], table=table)


def audit(base, host, request, *, progress=False, refresh=False):
    require(request == validate(host, request["files"]), "Unbound original reading")
    area = base.parent / "takeover-20261224" / "filing-readers30"
    paths, records = stores(base), {}
    for i, (path, (code, period, _, sha)) in enumerate(sorted(request["files"].items()), 1):
        found = resolve(path, paths)
        require(found and found[1] == sha, "Unverified source path on reading host")
        file = found[0]
        folder = next((area / k for k in NATIVE if (area / k / (sha + ".json.gz")).is_file()), None)
        require(folder is not None, "Missing retained native reading")
        data, tag = cached(file, sha, folder, refresh=refresh)
        records[path] = inspect(data, tag, code, period, path, paths, area / "scope-pages", refresh=refresh)
        if progress and i % 20 == 0:
            print("checked", i, flush=True)
    return dict(selection=SAMPLE, request=pin(request), host=host, records=records, **SAFETY)


def summary(records):
    rows = [v["table"] for v in records.values()]
    return dict(documents=len(records), pages=sum(v["pages"] for v in records.values()),
                physical=sum(len(v["scheduled"]) for v in records.values()),
                identities=Counter(v["status"] for v in records.values()), original=Counter(v["original"] for v in rows),
                conflicts=sum(any(v["disputes"]) for v in records.values()),
                with_native=sum(bool(v["native"]) for v in records.values()),
                tables=Counter(r["status"] for r in rows), routes=Counter(k for r in rows for k in r["tables"]),
                durations=Counter(v["mode"] for r in rows for v in r["tables"].values()))


def report(base, host, *, save=False, progress=False, refresh=False):
    if host == "dispatch":
        require(not refresh, "No reader refresh in dispatch")
        return dispatch(base, save=save)
    packet = audit(base, host, obtain(base, host), progress=progress, refresh=refresh)
    if save:
        persist(base / FOLDER / "readings", packet)
    return dict(proof=pin(packet), **summary(packet["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=["dispatch", *ORIGINALS])
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
