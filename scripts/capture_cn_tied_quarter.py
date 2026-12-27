"""Verify the dated 002181 directory and the two corresponding short reports and issuer notice."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil

import httpx

from scripts.capture_cn_advanced_documents import Bounded, _command_lock, observation, refusal, resolve, retrieve, write_json
from scripts.cn_listing_directory import params, publication, read_page
from scripts.report_cn_other_readings import DEFAULT, SAFETY, persist, pin, require, stores

FOLDER = "cn-tied-versions-20261228"
Q = ("002181", "9900003823", "20161026", "20161030")
PAGE = "b6566a7d1cae83777f391ac8cf8cf7459e8f3a38704c8578076f31e37ffdbc2f"
TITLES = "dc35c3e5ed9fa54849e6e21e8bc028897ad5f35367bd5e0057de33e527354900"
PRIOR = "21d8bda03f3b7a05e626575a39160581b54981deb718075cb6fa92b1f2ca3ce5"
A, B, LETTER, C, D = ("finalpage/2016-10-27/" + n + ".PDF" for n in
                      ("1202791822", "1202791824", "1202794026", "1202794027", "1202794028"))
PREVIOUS = {A: "14cc2d3aecda321152619ab87740b0708d41f6cb3fbc8d7ca828a591c5be9778",
            D: "0cd2a9243a3e9a04cdca99c46c391341d86f43ec62f1d89c8c617a9654dfd433"}
ADDITIONAL = [B, LETTER, C]
MAXIMUM = 4 * 2**20


def scoped(rows):
    chosen = {r[1]: r for r in rows if r[6] == "20161027"}
    require(len(rows) == 6 and pin(rows) == TITLES and set(chosen) == {*PREVIOUS, *ADDITIONAL}
            and all(r[0] == Q[0] and r[7] == "dated" for r in rows)
            and pin(sorted(r[:5] for p, r in chosen.items() if p != LETTER)) == PRIOR,
            "Unmatched issuer-day inventory or unexplained category difference")
    clocks = {r[3] for r in chosen.values()}
    require(len(clocks) == 1 and datetime.fromtimestamp(next(iter(clocks))/1000, timezone(timedelta(hours=8)))
            .isoformat() == "2016-10-27T00:00:00+08:00", "Inconsistent directory day")
    return chosen


def originals(base, host):
    require(host in ("server", "quantitative"), "Wrong earlier archive")
    paths = [p for p in stores(base) if p != base / FOLDER]
    present = {p: found[1] for p in [*PREVIOUS, *ADDITIONAL] if (found := resolve(p, paths))}
    require(present == (PREVIOUS if host == "quantitative" else {}), "Different prior inventory")
    return present


def check_day(base):
    """The original filtered directory remains on the server."""
    from scripts.cn_advanced_directory import population, inventory
    _, roll = population(base)
    records, _ = inventory(base, roll)
    rows = sorted(x[:5] for x in records[Q[0]].values() if "2016-10-27" in x[1])
    require(len(rows) == 4 and pin(rows) == PRIOR and not originals(base, "server"),
            "Wrong periodic inventory")
    return dict(proof=pin(rows), original=len(rows), **SAFETY)


def verify(root, client=None):
    entries = {}
    ledger = root / "ledger.json"
    require(not (root / "refused.json").exists(), "Earlier refusal")
    for path in ADDITIONAL:
        record = resolve(path, [root])
        if not record:
            require(client is not None and not ledger.exists() and
                    shutil.disk_usage(root).free >= 12 * 2**30 + MAXIMUM, "Incomplete or unavailable request")
            record = retrieve(Bounded(client, MAXIMUM), path, root)
        item = observation(*record)
        require(0 < item[2] <= MAXIMUM, "Invalid 002181 document length")
        entries[path] = item
    if client is not None and not ledger.exists():
        write_json(ledger, entries)
    require(ledger.exists() and json.loads(ledger.read_bytes()) == entries, "Different 002181 capture ledger")
    return entries


def collect(base=DEFAULT, *, fetch=False, save=False):
    src = originals(base, "quantitative")
    root = base / FOLDER
    data, receipt = read_page(root, params(*Q, 1), None)
    require(receipt == PAGE and data["totalAnnouncement"] == len(data["announcements"]), "Incomplete directory")
    titles = scoped([publication(r, *Q) for r in data["announcements"]])
    if fetch:
        with _command_lock(root, "three-versions") as ok:
            require(ok, "Tied quarter already in use")
            with httpx.Client(follow_redirects=False, event_hooks={"response": [lambda r: refusal(root, r)]}) as h:
                verify(root, h)
    records = verify(root)
    packet = dict(host="quantitative", filtered=PRIOR, directory=receipt, selection=pin(titles),
                  previous=src, added=records, **SAFETY)
    if save:
        persist(root / "received", packet)
    return dict(proof=pin(packet), documents=len(records), size=sum(v[2] for v in records.values()),
                first=records[B][1], last=records[C][1], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=["server", "quantitative"])
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    result = check_day(args.base) if args.host == "server" else collect(args.base, save=args.save)
    print(json.dumps(result, sort_keys=True))
