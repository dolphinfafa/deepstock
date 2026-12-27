"""Fixed issuer-only review of earlier annual and half-year covers for name-only historical filings."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path

import httpx

from deepstock.data.store import write_json
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_advanced_documents import observation, refusal
from scripts.capture_cn_advanced_identity import COVERS, HELD, INVENTORY, locations
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_documents import ANCHORS, PAPERS, YEARS

from scripts.cn_advanced_directory import (
    CATEGORIES, DOCUMENTS, FOLDER, IDENTITIES, PRIOR, discover, ordinal, population, ranges,
)
from scripts.cn_contemporary_directory import CATEGORIES as PAIR, FOLDER as PREVIOUS, earlier, start
from scripts.cn_issuer_directory import catalog, inspect, metadata
from scripts.cn_prior_directory import fetch_page, params
from scripts.cn_prior_fields import company
from scripts.cn_prior_sample import open_register
from scripts.cn_public_reports import resolve
from scripts.report_cn_advanced_evidence import COMBINED, DOCS, PROOFS, pin, require
from scripts.report_cn_prior_annual_matches import PROOFS as FY
from scripts.report_cn_prior_links import EARLY
from scripts.report_cn_prior_matches import PROOFS as INTRA

HELD_ROWS = "febdf7b47c015ffc95e6aefed21ee659fe68eeef40d870ff04b1941b81ac41a9"
ORIGINS = (FOLDER, DOCUMENTS, PRIOR, PRIOR + "/previous", PREVIOUS)


def subjects(base):
    _, roll = population(base)
    known, _ = discover(base, roll)
    require(pin(known) == IDENTITIES and len(set(known.values())) == len(known) == 504, "Changed issuer keys")
    titles = json.loads((base / DOCS / "sources.json").read_bytes())
    require(pin(titles) == COMBINED, "Changed full report titles")
    selected = {}
    for key, ledger in PROOFS.values():
        batch = open_register(base / DOCS / "readings", key)
        require(pin(batch["ledger"]) == ledger and not batch["secondary"], "Changed receipt manifest")
        for path, record in batch["records"].items():
            if record["status"] != "name_only":
                continue
            issuer, period, stamp, label, _ = titles[path]
            left, right = [record[k]["identity"] for k in ("pdfium", "pypdf")]
            require(company(left, right) == ("name_only", record["name"]) and record["complete"]
                    and record["period"] == period and record["code"] == issuer and path not in selected
                    and path[10:20].replace("-", "") == stamp, "Different named subject")
            selected[path] = dict(code=issuer, period=period, day=stamp, name=record["name"], title=label,
                                  organization=known[issuer])
    require(len(selected) == 488, "Different cover subjects")
    return selected


def target_days(items):
    days, orgs = defaultdict(set), {}
    for item in items.values():
        code, stamp, org = item["code"], item["day"], item["organization"]
        require(orgs.setdefault(code, org) == org and "20100101" <= item["period"] < stamp < "20201130",
                "Unverified code or target period")
        days[code].update(range(ordinal(start(stamp)), ordinal(stamp)))
    return days, orgs


def include(records, items, days):
    for entry in items:
        if metadata(entry[:4]):
            continue
        if ordinal(entry[1][10:20].replace("-", "")) in days:
            require(records.setdefault(entry[1], entry) == entry, "Multiple descriptions for one cover")


def schedule(base, people, *, origins=ORIGINS):
    requested, orgs = target_days(people)
    remaining = {k: set(v) for k, v in requested.items()}
    found, receipts, spans = {k: {} for k in requested}, {}, []
    for folder in origins:
        previous = catalog(base / folder)
        for (code, dates, category), pages in sorted(previous.items()):
            if category not in (CATEGORIES, PAIR) or code not in remaining:
                continue
            first, last = (x.replace("-", "") for x in dates.split("~"))
            interval = range(ordinal(first), ordinal(last) + 1)
            if remaining[code].isdisjoint(interval):
                continue
            rows, hashes = inspect(previous, code, first, last, category)
            require(all(v[1] == orgs[code] for v in pages.values()), "Unverified earlier issuer")
            include(found[code], rows, requested[code])
            remaining[code].difference_update(interval)
            spans.append([folder, code, first, last])
            for k, digest in hashes.items():
                require(receipts.setdefault(k, digest) == digest, "Conflicting public response")
    gaps = [[code, a, b] for code, missing in sorted(remaining.items()) for a, b in ranges(missing)]
    return found, receipts, spans, gaps


def choices(people, postings):
    mapped, all_papers = {}, {}
    for key, subject in sorted(people.items()):
        entries = postings[subject["code"]]
        eligible = earlier(subject, [entries[k] for k in sorted(entries)])
        for record in eligible["chosen"]:
            require(record["period"] < subject["period"] and record["day"] < subject["day"]
                    and all_papers.setdefault(record["path"], record) == record, "Incorrect historical cover")
        mapped[key] = eligible
    return mapped, all_papers


SUBJECTS = "ad624d9d203817fb939f0bf01e44067f691ac02be1452103980ae8accb2c6b90"
ELIGIBLE = "a9920a42e1bc9a9a0f8859ba2c8618b938a729c8c3b3e74f70798a819d106402"
PREVIOUS_PAGES = "becc376c372d82d3d2d89776c9c8bd36776d0a6c4d800ec250f05b52a4d71f12"
SPANS = "83e3c794f6dd970bb32eee71d4a3446b37729b14a6d089b4c59134bc7a43f68f"
INITIAL = "922f97df525dae6ac23759016d47c6f3f1cdccd3b5cd3f4f146ae3aa0e8ecee2"
MISSING = "cf6f118543929745afe9fbbabd1f0028b46f3f06142200ef88ef80251dcd4758"


def plans(base):
    people = subjects(base)
    active = {p: r for p, r in people.items() if r["title"] == "unmarked"}
    require(pin(people) == SUBJECTS and pin(active) == ELIGIBLE, "Changed earlier-paper request population")
    found, pages, spans, gaps = schedule(base, active)
    days, orgs = target_days(active)
    require(len(orgs) == 170 and sum(map(len, days.values())) == 122000
            and len(pages) == 226 and pin(pages) == PREVIOUS_PAGES and pin(spans) == SPANS
            and pin(found) == INITIAL and len(gaps) == 153 and pin(gaps) == MISSING
            and sum(ordinal(b) - ordinal(a) + 1 for _, a, b in gaps) == 70043,
            "Different historical issuer inventory")
    return people, active, found, gaps, days, orgs


def history(root, code, org, first, last, client):
    """Preserve exact issuer and dates, restrict new searches to annual and half-year categories."""
    group = {}
    total = None
    for page in range(1, 11):
        args = dict(params(code, org, first, last, CATEGORIES, page), category=PAIR)
        path, digest = fetch_page(root, args, client)
        body = json.loads(gzip.decompress(path.read_bytes()))
        if total is None:
            total = body["totalAnnouncement"]
        require(type(total) is int and 0 <= total <= 300 and body["totalAnnouncement"] == total
                and len(body.get("announcements") or []) == min(30, total - 30 * (page - 1)),
                "Changed report count")
        group[page] = args, org, path, digest
        if total <= 30 * page:
            break
    return inspect({(code, args["seDate"], PAIR): group}, code, first, last, PAIR)


def directory(base, client=None, *, progress=False):
    people, active, found, gaps, days, orgs = plans(base)
    return fill(base / COVERS, people, active, found, gaps, days, orgs, client, progress=progress)


def fill(root, people, active, found, gaps, days, orgs, client=None, *, progress=False):
    receipts = {}
    require(not (root / "refused.json").exists(), "Review previous refusal")
    for i, (code, first, last) in enumerate(gaps, 1):
        rows, records = history(root, code, orgs[code], first, last, client)
        require(not receipts.keys() & records.keys(), "Repeated issuer request")
        receipts.update(records)
        include(found[code], rows, days[code])
        if progress and (i == 1 or not i % 25 or i == len(gaps)):
            print(json.dumps(dict(complete=i, pages=len(receipts))), flush=True)
    mapped, candidates = choices(active, found)
    return people, mapped, candidates, receipts, found


PAGES = "3f749d5677fd8cb7469955594b84e6685eab01f22c3646a5053f510c9b41a5ab"
POSTINGS = "99d7f330123f8bc6f126d2d1e2a25dfe82011783c903be4628e6bdc31f1c83eb"
SELECTION = "df133202de25601776672ba994f11e8fe03bddfe60599bbf4eb18f07063daf75"
CANDIDATES = "357b21e9bf2413c973d539ab2b881798f3bf780f071780327ca1b71329e500a1"


def fixed(base, client=None, *, progress=False):
    people, mapped, candidates, receipts, found = directory(base, client, progress=progress)
    require(len(receipts) == 153 and sum(map(len, found.values())) == 1873 and len(candidates) == 932
            and [pin(v) for v in (receipts, found, mapped, candidates)] == [PAGES, POSTINGS, SELECTION, CANDIDATES],
            "Different issuer directory or choice of earlier covers")
    return people, mapped, candidates


def previous(base):
    saved = {}
    for area, proofs in ((PAPERS, INTRA), (YEARS, FY), (ANCHORS, EARLY)):
        key, _, ledger = proofs["quantitative"]
        rows = open_register(base / area / "readings", key)["ledger"]
        require(pin(rows) == ledger, "Changed earlier receipts")
        for p, entry in rows.items():
            require(saved.setdefault(p, entry) == entry, "Different earlier observation")
    for scope in ("previous", "additional"):
        key, ledger = PROOFS[scope]
        rows = open_register(base / DOCS / "readings", key)["ledger"]
        require(pin(rows) == ledger, "Changed neighbouring receipts")
        for p, entry in rows.items():
            require(saved.setdefault(p, entry) == entry, "Different neighbouring observation")
    return saved


def locate(base, candidates):
    known = previous(base)
    roots = locations(base, "server")
    rest = [d.parent for d in sorted(base.glob("cn-*/pdf")) if d.parent not in roots]
    inventory = {k: {} for k in ("server", "previous", "additional", "unheld")}
    verified = {}
    for p, item in sorted(candidates.items()):
        file = resolve(p, roots)
        require(file or not resolve(p, rest), "Unaccounted local receipt")
        if file:
            key = "server"
            verified[p] = observation(*file)
            require(p not in known or known[p][0] == verified[p][0], "Disagreeing host copies")
        elif p in known:
            key = "previous"
            verified[p] = known[p]
        elif item["role"] == "summary":
            key = "additional"
        else:
            key = "unheld"
        inventory[key][p] = [item["period"], item["code"], item["kb"]]
    return inventory, verified


def prepare(base, *, fetch=False, save=False, progress=False):
    root = base / COVERS
    if fetch:
        root.mkdir(parents=True, exist_ok=True)
        with _command_lock(root, "directory") as acquired:
            require(acquired, "Parallel issuer work prohibited")
            hooks = {"response": [lambda response: refusal(root, response)]}
            with httpx.Client(follow_redirects=False, event_hooks=hooks) as client:
                people, mapped, candidates = fixed(base, client, progress=progress)
    else:
        people, mapped, candidates = fixed(base)
    inventory, verified = locate(base, candidates)
    require(pin(verified) == HELD_ROWS and all(pin({p: verified[p] for p in inventory[k]}) == proof
            for k, proof in HELD.items()), "Different earlier receipt inventory")
    for scope, rows in inventory.items():
        n, kb, key = INVENTORY[scope]
        require(len(rows) == n and sum(r[-1] for r in rows.values()) == kb and pin(rows) == key,
                "Changed earlier issuer sample")
        file = root / (scope + ".json")
        if save and not file.exists():
            write_json(file, rows)
        if save or file.exists():
            require(json.loads(file.read_bytes()) == rows, "Different earlier manifest")
    return dict(subjects=len(people), active=len(mapped), organizations=len({people[p]["organization"] for p in mapped}),
                earlier=len(candidates), roles=Counter(r["role"] for r in candidates.values()),
                evidence={k: len(rows) for k, rows in inventory.items()}, directory=PAGES, selection=SELECTION,
                strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(prepare(**vars(cli.parse_args())), sort_keys=True))
