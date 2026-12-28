"""Reopen the two 2013 isolated closing labels and their actual prior dates. Offline CLI."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import time

import httpx

from scripts.cn_monthly_volume_resolution import (
    PROOF as RESOLUTION, ROOT, SAFETY, STORE, alternate, extract, load, paired, persist, pin, project,
    require, selection, verify,
)


SAMPLE = (
    ("002089.SZ", ["20130805", "20130806"], 91057952, "8ac358777b4fef6e6c3919c4f9a97c6b9a37efa1632c7cdeee1c539d2ac30965"),
    ("002418.SZ", ["20130201", "20130204"], 78188637, "63d76e4c754e906a43e0cbf44e573fa5f1f99e455ba8c2f1b99d105d691842ae"),
)
PROOF = "ab8484e6fa18fe6512c857bd4034e511bbad947d312cd9faedec19b48c98bd39"


def checked(root):
    study = load(root / "checks", RESOLUTION)
    targets = [(r["symbol"], v["day"]) for r in study["records"] for v in r["dates"]
               if v["main"] and v["primary"] and v["primary"]["only_close"]]
    require(targets == [(s, dd[1]) for s, dd, _, _ in SAMPLE], "Different isolated closing observations")
    prior = root.parent / alternate.ROOT.name
    names, files, days = alternate.ordered(prior)
    for s, dates, size, digest in SAMPLE:
        require(s not in names and days[s] == dates and files[s]["size"] == size == files[s]["lfs"]["size"]
                and files[s]["lfs"]["sha256"] == digest and not (prior / "source" / pin(files[s])).exists(),
                "Wrong earlier sample or file identity")
    return study, files


def capture(root, authorization):
    require(root == ROOT and os.name == "nt" and authorization == (RESOLUTION, pin(SAMPLE), 169246589),
            "Unexpected additional request")
    folder = root / "isolated"
    with alternate._command_lock(root, "two") as active:
        require(active and not (folder / "source").exists(), "Previous request or source busy")
        _, files = checked(root)
        folder.mkdir(exist_ok=True)
        budget = sum(x[2] for x in SAMPLE)
        require(budget == 169246589, "Different bytes")
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=httpx.Timeout(210, connect=20)) as client:
            for s, dates, size, _ in SAMPLE:
                time.sleep(2.2)
                raw, _ = alternate.obtain(folder, files[s], budget, client)
                values = alternate.extract(raw, s, dates, compute=paired)
                require(len(values) == 2, "Partial dates")
                budget -= size
                print("verified", s, size, budget, flush=True)
        require(not budget, "Missing file")


def labels(entries):
    positive = [r[0] for r in entries if r[1]]
    morning = [v for v in positive if v <= 690]
    afternoon = [v for v in positive if v >= 780]
    require(positive and len(positive) == len(morning)+len(afternoon), "Missing or invalid clock")
    return dict(first=positive[0], morning=len(morning), morning_last=morning[-1] if morning else None,
                afternoon=len(afternoon), afternoon_first=afternoon[0] if afternoon else None,
                closing=900 in positive, last=positive[-1])


def primary(symbol, day, entries):
    return dict(identity=pin(project(symbol, day, entries)), **labels(entries))


def secondary(symbol, day, entries):
    profile = alternate.summary(symbol, day, entries)
    extra = paired(symbol, day, entries)
    return dict(identity=pin(extra), total=extra["shares"], paused=profile["paused"],
                pause_missing=profile["pause_missing"], paused_active=profile["paused_active"],
                afternoon_paused=sum(t >= 780 and pause == 1 for t, _, pause in entries), **labels(entries))


def inspect(root):
    study, files = checked(root)
    source = root.parent / STORE.name
    _, previous, _, _ = selection(source)
    cases = {(r["symbol"], v["day"]): v for r in study["records"] for v in r["dates"]}
    rows = []
    for s, dates, _, _ in SAMPLE:
        raw, a = verify(source, previous[s])
        before = extract(raw, s, dates, compute=primary)
        body, b = alternate.reopen(root / "isolated", files[s])
        after = alternate.extract(body, s, dates, compute=secondary)
        for d, old, new in zip(dates, before, after, strict=True):
            original = cases[s, d]
            require(original["main"] == (d == dates[1]) == original["primary"]["only_close"]
                    and old["identity"] == pin(original["primary"]) and original["alternate"] is None,
                    "Unexpected existing activity")
            same = original["primary"]["shares"] == new.pop("total")
            rows.append(dict(symbol=s, day=d, main=original["main"], sources=[a, b], first=old, second=new, same=same))
    return dict(host="quantitative", inputs=[RESOLUTION, pin(SAMPLE)], records=rows, **SAFETY)


def report(root=ROOT, *, save=False):
    doc = inspect(root)
    require(pin(doc) == PROOF, "Changed isolated closing evidence")
    if save:
        persist(root / "late", doc)
    return dict(proof=PROOF, records=doc["records"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=ROOT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
