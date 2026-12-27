"""Verify the preceding type 1 population of the same 2,487 advancing issuer months."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import httpx

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_advanced_documents import refusal
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_advanced_directory import (
    AREA, CATEGORIES, DOCUMENTS, FOLDER, IDENTITIES, LOOKUP, PRIOR, REGISTER, add, coverage, discover, load,
    ordinal, pin, population, require, reuse, window,
)
from scripts.cn_release_stream import DIGEST, day, roles

EARLIER = "cn-advanced-preceding-20261227"
TITLES = "0f1c14f74b1dc940e2d1f634f273b1853cddc1c5ba2733c9704f8b8351863834"
PAGES = "d60b16ae759d1b4b66fc6a81d41952d8da5d3badf246131633b1b3cf1bb2159e"
ORIGINAL = "5cad953e8dcdb8351f4bd24dd78c1b369a1328259083270fe25e10f17bdb423b"
SCOPED = "b2facca28b9c776dd829f0f84b24886966ec4ced54711ab44f042a9d7af73ba1"
GAPS = "c507053bb3ac5da25a41e6515410c1d3ea0f0b8e1ee9dc7965e7822487a42c68"
ENTRIES = "fb9a33b1f244f802b29e13e227de835ffd6d716df1442e108b6c7add07c77e0e"
SPANS = "af5a76bd94384e4ac9da4f1a161fe57cd99dfbf258f8a39ea6308a7b9d67b7a6"
HELD = "4afc6a4cd0f8b153730185ebf78d3f75d542d1f78e55cb307c5f7fcfd3d39449"


def signature(terms):
    return pin([[*k, v] for k, v in sorted(terms.items())])


def old_side(rows, versions):
    terms = defaultdict(list)
    missing = Counter()
    for code, cut, group, version in rows:
        issuer, state, signed, _ = versions[version]
        current = state["1"]
        require(pin(versions[version]) == version and issuer == code and current[0][0] == "current"
                and current[0][1] < state["joined"][0][1] and len(current) == len(roles(current[0][1]))
                and {r[0]: r[1] for r in current} == roles(current[0][1])
                and exchange_symbol(code, cut) == code, "Changed original dates or components")
        absent = []
        for role, period, stamp, token, sources, *_ in current:
            if stamp is None:
                require(token is None and role in ("annual", "interim"), "Unexpected missing original amount")
                absent.append(role)
                missing[role] += 1
                continue
            require(sources == ["1"] and "20091231" <= day(period) < day(stamp) < day(cut) <= "20201130"
                    and DIGEST.fullmatch(token) and exchange_symbol(code, stamp) == code, "Unverified earlier source")
            terms[code[:6], period, stamp, token].append([cut, role, code])
        require(len(absent) == int(group == "new_period_addition") == int(signed["1"] is None),
                "Changed original availability")
    return dict(terms), missing


def original(base):
    rows, roll = population(base)
    stream = load(base / AREA / "stream", REGISTER)
    terms, missing = old_side(rows, stream["versions"])
    require(signature(terms) == ORIGINAL and len(terms) == 1575 and len(set(terms) & set(roll)) == 367
            and missing == {"annual": 328, "interim": 23}, "Wrong preceding term population")
    earlier = {k: v for k, v in terms.items() if k[1] >= "20100101"}
    require(signature(earlier) == SCOPED and len(earlier) == 1572 and sum(map(len, earlier.values())) == 5291
            and sum(len(v) for k, v in terms.items() if k not in earlier) == 9, "Different period boundary")
    return rows, roll, earlier


def schedule(base):
    rows, roll, earlier = original(base)
    known, lookup = discover(base, roll)
    require(pin(known) == IDENTITIES and len(known) == 504 and pin(lookup) == LOOKUP, "Unknown issuer mapping")
    wanted = coverage(earlier)
    gaps, papers, spans, held = reuse(base, wanted, known, trees=(FOLDER, DOCUMENTS, PRIOR, PRIOR + "/previous"))
    require(wanted.keys() == known.keys() and len(gaps) == 373 and len(held) == 690 and len(spans) == 628
            and sum(map(len, wanted.values())) == 346583 and sum(map(len, papers.values())) == 6289
            and sum(ordinal(b) - ordinal(a) + 1 for _, a, b in gaps) == 66328
            and [pin(v) for v in (gaps, papers, spans, held)] == [GAPS, ENTRIES, SPANS, HELD],
            "Different earlier directory inventory")
    return rows, earlier, known, wanted, gaps, papers


def inventory(base, client=None, *, progress=False):
    rows, earlier, known, wanted, gaps, papers = schedule(base)
    root = base / EARLIER
    require(not (root / "refused.json").exists(), "Review a previous refusal")
    receipts = {}
    for i, (code, first, last) in enumerate(gaps, 1):
        batch, hashes = window(root, code, known[code], first, last, CATEGORIES, client)
        require(not receipts.keys() & hashes.keys(), "Repeated interval")
        receipts.update(hashes)
        add(batch, code, known[code], wanted[code], papers[code])
        if progress and (i == 1 or i % 50 == 0 or i == len(gaps)):
            print(json.dumps(dict(intervals=i, pages=len(receipts))), flush=True)
    require(len(receipts) == 373 and pin(receipts) == PAGES and pin(papers) == TITLES
            and sum(map(len, papers.values())) == 7554, "Changed preceding coverage or receipt inventory")
    return rows, earlier, papers, receipts


def report(base, *, fetch=False, progress=False):
    if fetch:
        root = base / EARLIER
        root.mkdir(exist_ok=True, parents=True)
        with _command_lock(root, "directory") as acquired:
            require(acquired, "Parallel issuer lookup")
            hooks = {"response": [lambda response: refusal(root, response)]}
            with httpx.Client(follow_redirects=False, event_hooks=hooks) as client:
                rows, earlier, papers, receipts = inventory(base, client, progress=progress)
    else:
        rows, earlier, papers, receipts = inventory(base)
    return dict(months=len(rows), terms=len(earlier), entries=sum(map(len, papers.values())), pages=len(receipts),
                titles=pin(papers), extra=pin(receipts), strategy_input_approved=False, holdout_locked=True,
                outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
