"""Retain the competing fields in 42 historical reports and distinguish their physical locations."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from deepstock.data.store import digest
from scripts.cn_issuer_coordinates import geometry
from scripts.cn_primary_intervals import issues, stores
from scripts.cn_primary_introductions import ORDERS, READERS, VERSIONS, extract, introduction, opening, same_engines
from scripts.cn_public_reports import resolve
from scripts.report_cn_interval_links import FOLDER, RESULT, final, known_names
from scripts.report_cn_issuer_notice_evidence import (
    DEFAULT, PROOF, READINGS as ANNOUNCEMENTS, ROOT, SAFETY, SELECTION, load, persist, pin, require,
)
from scripts.report_cn_layout_review import A_SHARE, DATING, FORMS, INDICATOR, MARKET, YEARS, norm

AUDIT = "f0eae22b6d466a3af7f3d7b9560e975d843d74eae3b8b44b82034eb3cbc5b6ff"
LOCATION = "cn-issuer-printed-20261228"
STOCK = re.compile(r"(?<![0-9])(?:00[0123]|60[0135])\d{3}(?![0-9])")
CONTACT = re.compile(r"\u90ae\u7f16|\u90ae\u653f\u7f16\u7801|\u5730\u5740|\u7535\u8bdd|\u4f20\u771f|\u5f00\u6237\u884c")
CORP = "\u80a1\u4efd\u6709\u9650\u516c\u53f8"
CITATION = re.compile("\u5ba1\u8ba1|\u62ab\u9732|\u98ce\u9669|\u8463\u4e8b\u5173\u4e8e|\u8bae\u6848|\u4f1a\u8ba1\u5e08|\u5e74\u5ea6\u62a5\u544a\u53ca|\u5e74\u5ea6\u62a5\u544a\u548c")
CAPTIONS = {k: re.compile(r"(?<![0-9])(20[0-2][0-9])\u5e74?" + part + "\u62a5\u544a")
            for k, part in FORMS.items()}


def scope(base):
    earlier = load(base / FOLDER / "interval-links", RESULT)
    preceding = load(base / ROOT / "links", PROOF)
    first, latest, registry, ids, opened, _ = issues(base)
    excluded = set(preceding["confirmed"]) | set(earlier["confirmed"])
    pending, selected = [], set()
    for row in preceding["records"]:
        if row["now"]:
            continue
        missing = sorted(set(row["paths"]).intersection(opened) - excluded)
        require(missing and row["cutoff"] > max(ids[p]["day"] for p in missing)
                and all(ids[p]["code"] == row["code"][:6] for p in missing), "Unbound issuer observation")
        pending.append(dict(code=row["code"], cutoff=row["cutoff"], reasons=row["reasons"],
                            normal=row["normal"], pending=missing))
        selected.update(missing)
    require(len(pending) == 144 and sum(r["normal"] for r in pending) == 118 and len(selected) == 42,
            "Different remaining identity coverage")
    scope, inputs, _, decisions, _ = final(base)
    require(decisions == earlier["decisions"], "Changed earlier windows")
    prior = first["held"] | latest["directory"]["recovered"]
    names = known_names(ids, registry["readings"], prior, inputs, scope["files"])
    observed = load(base / ROOT / "readings", ANNOUNCEMENTS)
    notices = load(base / ROOT / "scope", SELECTION)
    for path, doc in observed["results"].items():
        record = notices["files"][path]
        for view in doc["fields"].values():
            for word in [view["legal"], *view["changes"]]:
                if word:
                    names[word].add((record["code"], record["organization"]))
    targets = {p: ids[p] for p in sorted(selected)}
    require(pin(pending) == "36f4aaa112771d71ba1bc769c65d3c7e073dc8ecdca293ddfc8c1b2046c0fbb4"
            and pin(targets) == "b44b3d509ff393f5c1bad81b593be16745847cd5698685501fe0e61880069fcd",
            "Changed residual subjects or assignments")
    return pending, targets, names, first["documents"], registry


def relative(line, start, issuer):
    """Require a different explicit incorporated company in the same definition or quoted abbreviation."""
    prefix = line[:start]
    if prefix.count(CORP) != 1:
        return None
    intro, tail = prefix.split(CORP)
    if len(tail) > 40 or len(intro) < 2 or any(
            pin(intro[-n:] + CORP) == issuer for n in range(2, min(len(intro), 39)+1)):
        return None
    if "\u6307" in intro and len(intro.rsplit("\u6307", 1)[1]) >= 2 and "\u672c\u516c\u53f8" not in intro:
        return "definition"
    if "\u7b80\u79f0" in tail and "(" in tail:
        return "abbreviation"
    return None


def lines(pages, issuer):
    """Enumerate every location tested by the earlier label, standalone and market predicates."""
    entries = []
    for n, page in enumerate(pages, 1):
        for j, raw in enumerate(page.splitlines(), 1):
            line = norm(raw)
            explicit = {m.start(1): m for m in INDICATOR.finditer(line) if A_SHARE.fullmatch(m[1])}
            market = MARKET.search(line) and not CONTACT.search(line)
            standalone = n == 1 and A_SHARE.fullmatch(line)
            for m in STOCK.finditer(line):
                right = explicit.get(m.start())
                if not (right or market or standalone):
                    continue
                label = "label" if right else "cover" if standalone else "market"
                kind = relative(line, right.start(), issuer) if right else None
                entries.append(dict(page=n, line=j, code=m[0], label=label, usage=kind, source=pin(line)))
    return entries


def titles(pages):
    """Keep per-line and joined header references. Do not erase disagreeing dates."""
    findings = []
    for n, page in enumerate(pages[:2], 1):
        parts = [norm(line) for line in page.splitlines() if norm(line)]
        for sep in ("", "|"):
            text = sep.join(parts)[:1350].translate(YEARS).translate(DATING)
            for suffix, pattern in CAPTIONS.items():
                for hit in pattern.finditer(text):
                    segment = text[max(0, hit.start()-45):hit.start()] + "|" + text[hit.end():hit.end()+34]
                    findings.append(dict(page=n, period=hit[1]+suffix, joined=not sep, offset=hit.start(),
                                         reference=bool(CITATION.search(segment)), context=pin(segment)))
    return findings


def tracks(words):
    result = []
    for word in sorted(words, key=lambda w: (w.y, w.x)):
        if not result or word.y - result[-1][0].y > 3.0:
            result.append([])
        result[-1].append(word)
    return [sorted(row, key=lambda w: w.x) for row in result]


def locate(file, spec, views):
    seen = sorted({k["page"] for r in views.values() for k in r["codes"]} | {1, 2})
    markers = []
    for number in seen:
        words = geometry(file, number, number)[number]
        for row in tracks(words):
            line = "".join(w.value for w in row)
            left = min(w.x for w in row)
            top = min(w.y for w in row)
            bottom = max(w.bottom for w in row)
            meta = dict(page=number, origin=[round(left, 2), round(top, 2)], height=round(bottom-top, 2),
                        source=pin(line))
            for k in lines([line], spec["company"]):
                if k["label"] == "label":
                    markers.append(dict(meta, code=k["code"], use=k["usage"]))
            if number <= 2:
                for title in titles([line]):
                    if title["joined"]:
                        markers.append(dict(meta, period=title["period"]))
    return markers


def inspect(base, path, spec, earlier, registry):
    file, sha = resolve(path, stores(base))
    prior = registry["readings"][path]
    decision = registry["decisions"][path]
    require(sha == earlier["document"] == prior["source"] and prior["status"] == spec["status"],
            "Changed original version")
    native = extract(file, limit=10)
    require(native["readers"] == VERSIONS, "Unexpected number of independent readers")
    pages = {k: opening(file, "-"+k, 10) for k in ORDERS} | native["pages"]
    errors = any(native["issues"].values()) or len(set(map(len, pages.values()))) != 1
    require(errors == prior["errors"], "Different earlier extraction status")
    views = {}
    for k, text in pages.items():
        before = prior["views"][k]
        require(introduction(text, spec["code"], spec["period"]) == before, "Different original reading")
        codes = lines(text, spec["company"])
        require(any(r["code"] != spec["code"] for r in codes) == (before["intro"]["printed"] == "other_code"),
                "Changed earlier code warning")
        views[k] = dict(codes=codes, captions=titles(text), proof=pin(before), page_count=len(text))
    focus = earlier["result"] in ("other_code", "competing_caption")
    physical = locate(file, spec, views) if focus else []
    require(digest(file) == sha, "Source changed during inspection")
    return dict(source=sha, previous=earlier["result"], earlier=pin(decision), errors=errors, views=views,
                physical=physical)


def attribute(spec, observations):
    """A foreign label must be in an explicit definition or abbreviation on the same physical line."""
    code = spec["code"]
    physical = observations["physical"]
    own = {k["page"] for k in physical if k.get("code") == code and not k["use"]}
    other = {(k["page"], k["code"]): k["use"] for k in physical if "code" in k and k["code"] != code}
    if len(other) != sum("code" in m and m["code"] != code for m in physical):
        return False, []
    if not all(page > 1 and tag in {"definition", "abbreviation"} for (page, _), tag in other.items()):
        return False, []
    support = defaultdict(set)
    printed = []
    for mode, view in observations["views"].items():
        for k in view["codes"]:
            page, value = k["page"], k["code"]
            if value == code:
                if k["label"] == "label" and page in own and not k["usage"]:
                    printed.append(mode)
                continue
            if k["label"] != "label" or (page, value) not in other or k["usage"] != other[page, value]:
                return False, []
            support[page, value].add(mode)
    valid = support.keys() == other.keys() and all(same_engines(m) for m in support.values())
    return valid, sorted(set(printed))


def distinguish(spec, observations):
    """Require the subject title and repeated heading. A conflicting heading is always a veto."""
    period = spec["period"]
    physical = [f for f in observations["physical"] if "period" in f]
    cover = any(t["page"] == 1 and t["period"] == period for t in physical)
    repeat = any(t["page"] == 2 and t["origin"][1] <= 100 and t["period"] == period for t in physical)
    others = [f for f in physical if f["period"] != period]
    if not cover or not repeat or any(k["page"] == 1 or k["origin"][1] <= 100 for k in others):
        return "caption_conflict", []
    rivals = {(f["page"], f["period"]) for f in others}
    support = defaultdict(set)
    valid = []
    for k, r in observations["views"].items():
        if any(c["page"] == 1 and c["period"] == period for c in r["captions"]):
            valid.append(k)
        for c in r["captions"]:
            if c["period"] != period:
                if (c["page"], c["period"]) not in rivals or c["offset"] < 100 or not c["reference"]:
                    return "other_citation", []
                support[c["page"], c["period"]].add(k)
    if support.keys() != rivals or not all(same_engines(m) for m in support.values()):
        return "other_citation", []
    return ("body_reference" if rivals else "exact"), valid


def resolve_fields(spec, observations, decision, aliases):
    kind = observations["previous"]
    if kind not in {"other_code", "competing_caption"}:
        return dict(verdict="unchanged", accepted=False)
    word = decision["word"]
    ok = bool(word and word == spec["company"] and decision["compatible"] and
              aliases.get(word) == {(spec["code"], spec["organization"])} and not observations["errors"])
    codes, direct = attribute(spec, observations)
    title, readers = distinguish(spec, observations)
    corroborated = sorted(set(readers).intersection(decision["votes"]))
    labelled = sorted(set(direct).intersection(corroborated))
    dates = title in {"exact", "body_reference"} and same_engines(corroborated)
    if not ok or spec["status"] != "unmarked":
        reason = "version_or_name"
    elif not codes:
        reason = "unresolved_code"
    elif not dates:
        reason = "unresolved_period"
    elif not same_engines(labelled):
        reason = "needs_earlier"
    else:
        reason = "direct"
    return dict(verdict=reason, accepted=reason == "direct", period=title, attributed=codes, names=corroborated,
                labelled=labelled, clean=ok)


def inspect_all(base):
    cases, selected, names, first, registry = scope(base)
    records, decisions = {}, {}
    for p, item in selected.items():
        rec = inspect(base, p, item, first[p], registry)
        records[p] = rec
        decisions[p] = resolve_fields(item, rec, registry["decisions"][p], names)
    return dict(source=PROOF, issuer=ANNOUNCEMENTS, cases=cases, selected=selected, records=records,
                decisions=decisions, **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = inspect_all(base)
    require(pin(packet) == AUDIT, "Changed original fields")
    if save:
        persist(base / LOCATION / "printed", packet)
    return dict(proof=pin(packet), cases=len(packet["cases"]), documents=len(packet["records"]),
                counts=Counter(v["verdict"] for v in packet["decisions"].values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
