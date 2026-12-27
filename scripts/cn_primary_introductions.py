"""Look for complete corporate names in printed captions without recovering partial tokens or inferring identities."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from deepstock.data.store import digest
from scripts.cn_contemporary_covers import identify, opening
from scripts.cn_primary_covers import reviewed
from scripts.cn_prior_text import VERSIONS, extract
from scripts.cn_public_reports import resolve
from scripts.report_cn_anchor_effects import EVIDENCE, FOLDER
from scripts.report_cn_layout_review import HEADER, LEGAL, NON_NAME, caption
from scripts.report_cn_other_readings import DEFAULT, SAFETY, persist
from scripts.report_cn_primary_links import PRINTED
from scripts.report_cn_primary_positions import AREA, READING, load, pin, require, stores
from scripts.report_cn_interim_comparisons import norm

REGISTER = "1a5f9ceb7ba093fd314e4fa3dd52e3ca80e8779ef5192976c30de65db4f2dc60"
RULINGS = "248f2cac49fbaaf4d6bb785832f8fd291dc168586acf2c2f773eeb2f9c4b4948"
PROOF = "fb19155f05f0ca8dfb74a86c1909bf905574fd6851515dd15fa725c3c5264e27"
OPEN = "6904d681ec7159e91013572f7b1cc978aa3acc92b0347bacfee254ee71de846d"
MISSING = "f17b3ed9f4d6de62acd91ba6b398ae5af67717aee51b954cdb24d0d96e3c066e"
ORDERS = ("layout", "raw")
READERS = ("pdfium", "pypdf")
TITLES = re.compile(r"20[0-2][0-9]\u5e74?(?:\u7b2c?[\u4e00\u4e0913]\u5b63\u5ea6|\u534a\u5e74\u5ea6|\u5e74\u5ea6|\u5ea6)\u62a5\u544a(?:\u5168\u6587|\u6b63\u6587)?")
SIGNATURE = re.compile(r"\u8463\u4e8b\u4f1a(?:[0-9]{4}[-./][0-9]{1,2}[-./][0-9]{1,2})?")
END = re.compile(r"(?:\u5355\u4f4d:|20[0-2][0-9]\u5e74)")
LABEL = re.compile(r"(?:\u516c\u53f8(?:\u7684)?(?:\u6cd5\u5b9a)?(?:\u4e2d\u6587)?(?:\u5168\u79f0|\u540d\u79f0)|\u4e2d\u6587\u540d\u79f0|\u4f01\u4e1a\u540d\u79f0):?")


def observation(text, page, line, period):
    """A complete, uninterrupted corporate name must begin the field and have a verified right boundary."""
    clean = norm(text)
    heading = HEADER.match(clean)
    prefix = heading[0] if heading else ""
    rest = clean[len(prefix):]
    match = LEGAL.match(rest)
    if not match:
        return None
    legal = match[1]
    tail = rest[match.end():]
    if NON_NAME.search(legal) or legal[0].isdigit() or "\u80a1\u4efd\u6709\u9650\u516c\u53f8" in legal[:-6]:
        return None
    if prefix:
        if tail and not END.match(tail):
            return None
        role = "corporate" if LABEL.fullmatch(prefix) else "preparer"
    elif not tail and page == 1 and line <= 24:
        role = "standalone"
    elif page == 1 and line <= 24 and SIGNATURE.fullmatch(tail):
        role = "board"
    elif line <= 4 and TITLES.fullmatch(tail) and caption([tail], period) == "exact":
        role = "title" if page == 1 else "running"
    else:
        return None
    return dict(name=pin(legal), role=role, page=page, line=line, source=pin(text))


def introduction(pages, code, period):
    require(0 < len(pages) <= 10, "Unregistered pages")
    intro = identify(pages, code, period)
    rows = []
    for pg, text in enumerate(pages, 1):
        for position, line in enumerate(text.splitlines(), 1):
            if item := observation(line, pg, position, period):
                rows.append(item)
    occurrences = Counter((r["name"], r["page"]) for r in rows if r["role"] == "running")
    repeated = Counter(k for k, _ in occurrences)
    retained = sorted({r["name"] for r in rows if r["role"] != "running" or repeated[r["name"]] >= 2})
    return dict(scope=pin(pages), intro=intro, claims=rows, supported=retained)


def same_engines(views):
    """Both Poppler orders belong to one engine."""
    return bool(set(views).intersection(ORDERS) and set(views).intersection(READERS))


def agreement(views, known, original, version, errors):
    require(set(views) == set(ORDERS + READERS), "Missing independent reader")
    apparent = set()
    names = defaultdict(list)
    labelled, exact = set(), set()
    for mode, view in views.items():
        item = view["intro"]
        if item["legal"]:
            apparent.add(item["legal"])
        apparent.update(x["name"] for x in view["claims"])
        if item["corrected"] == item["original"] == "exact":
            exact.add(mode)
        for word in view["supported"]:
            names[word].append(mode)
        if item["printed"] in PRINTED:
            labelled.add(mode)
    competing = any(v["intro"]["original"] in ("other", "multiple") for v in views.values())
    other_code = any(v["intro"]["printed"] == "other_code" for v in views.values())
    evidence = set().union(*(set(v) for v in names.values()))
    word = next(iter(apparent)) if len(apparent) == 1 else None
    compatible = bool(word and (not known or pin(word) == known) and (not original or word == original))
    if errors:
        result = "reader"
    elif other_code:
        result = "other_code"
    elif competing:
        result = "competing_caption"
    elif len(apparent) > 1:
        result = "competing_name"
    elif not same_engines(exact & evidence):
        result = "insufficient"
    elif not compatible:
        result = "name_disagreement"
    elif version != "unmarked":
        result = "marked"
    elif same_engines(exact & evidence & labelled):
        result = "direct"
    else:
        result = "name_only"
    return dict(result=result, word=word, names=len(apparent), period=sorted(exact), votes=sorted(evidence),
                printed=sorted(labelled), compatible=compatible, matching=sorted(exact & evidence & labelled))


def read_all(base):
    original = load(base / AREA / "readings", READING)
    anchors = load(base / FOLDER / "effects", EVIDENCE)
    choices = anchors["documents"]
    pending = sorted(p for p, v in choices.items() if not v["routes"]["combined"])
    focus = sorted(p for p, v in choices.items() if v["result"] == "missing_name")
    require(len(pending) == 81 and pin(pending) == OPEN and len(focus) == 33 and pin(focus) == MISSING,
            "Changed count or prior review")
    roots = stores(base)
    results = {}
    for p, decision in sorted(choices.items()):
        file, sha = resolve(p, roots)
        spec = original["docs"][p]
        before = original["general"][p]
        require(sha == spec["source"] == decision["document"] == before["source"]
                and spec["period"] < spec["day"] == p[10:20].replace("-", "") < "20201130",
                "Changed original source or calendar")
        data = extract(file, limit=10)
        require(data["readers"] == VERSIONS and digest(file) == sha, "Changed text engine or original")
        contents = {k: opening(file, "-"+k, 10) for k in ORDERS}
        contents.update({k: data["pages"][k] for k in READERS})
        views = {tag: introduction(pages, spec["code"], spec["period"]) for tag, pages in contents.items()}
        errors = any(data["issues"].values()) or len(set(map(len, contents.values()))) != 1
        results[p] = dict(source=sha, views=views, errors=errors, previous=decision["result"],
                          registered=before["name"], status=spec["title"])
    require(len(results) == 111, "Missing controls")
    return results


def records(base):
    ids = reviewed(base)["identities"]
    readings = read_all(base)
    votes = {p: agreement(r["views"], r["registered"], ids[p]["company"], r["status"], r["errors"])
             for p, r in readings.items()}
    require(pin(readings) == REGISTER and pin(votes) == RULINGS, "Different original introduction checks")
    return dict(previous=EVIDENCE, input=READING, readings=readings, decisions=votes, **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = records(base)
    require(pin(packet) == PROOF, "Introduction register changed")
    counts = Counter(v["result"] for p, v in packet["decisions"].items()
                     if packet["readings"][p]["previous"] == "missing_name")
    if save:
        persist(base / FOLDER / "introductions", packet)
    return dict(proof=pin(packet), names=counts, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
