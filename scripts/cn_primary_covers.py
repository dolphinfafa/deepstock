"""Recover the earlier full and summary evidence behind 341 unresolved issuer identities."""
from __future__ import annotations

from collections import defaultdict

from scripts.cn_advanced_identity import ORIGINS, schedule
from scripts.cn_contemporary_covers import decision, identify, opening
from scripts.cn_contemporary_directory import FOLDER, earlier, plan, start
from scripts.cn_native_components import ORIGINAL
from scripts.cn_public_reports import resolve
from scripts.report_cn_advanced_names import COVERS as ADVANCED, fixed, read_covers
from scripts.report_cn_contemporary_identity import PRINTED, VETO, anchors, map_names, verify_link
from scripts.report_cn_identity_residuals import COVER_FILE, retained
from scripts.report_cn_issue_versions import IDS
from scripts.report_cn_layout_review import match, names_index
from scripts.report_cn_primary_pages import AREA, PAGES, READING, load, pin, require, stores
from scripts.report_cn_revised_amounts import reviewed

DESTINATION = "cn-primary-checks-20261228"
SCOPE = "589bf69bff43d39601bb122b920647290e1ccba7612eac2c6162e33922f47dfe"
USES = "707c4df0ece09afc9a600342e4feca4db9f9af27f9540e154591457e4d2efe38"
INTRO = "49e93e5ce58a2f10277f3946b35c2e57a7dc63171e6b367f0bc0d929e3b9897a"
EXTENDED = "c6a1ebb5ba25cbb639f31411c5b697228da2bf6b27297e0cce43c839c85fb094"
LINKS = "70df42c2b8cdcc466905f42e93a4e00fb254c6d534140f69fcf04a7462e7eca0"
REPORTS = "823c61b4318098b8695c4f8f5ef3befc78df26182cd710de25281ea47712bf03"
HISTORY = "fb0fd766cac406b0738af1730212843e8c7a97e03a2ed2a1ccba309c2cd5da19"
SPANS = "690dba858e134fa0b5a5e343ba9aab9b391bc5cf5a55ed098e8d7919e98a4c90"
NEW = "e3259267fa0a95627fe10cdc81ff234a46cd26d6eb779fb143ce3fe4eed250dd"


def assignments(rows, docs):
    cases = [r for r in rows if r["category"] == "identity"]
    uses = defaultdict(list)
    for row in cases:
        require(row["tests"]["same"] and not row["tests"]["linked"], "Wrong original question")
        for role, term in row["fields"].items():
            for p in term["paths"]["exact"]:
                uses[p].append([row["code"], row["cutoff"], role, docs[p]["identity"]])
    weak = {p for p in uses if docs[p]["identity"] not in IDS}
    require(pin(cases) == SCOPE and pin(uses) == USES and len(cases) == 341
            and len(uses) == 225 and len(weak) == 99 and sum(r["normal"] for r in cases) == 287,
            "Changed set of reports or readings")
    return cases, uses, weak


def read(path, roots, previous, expected, pages):
    file, sha = resolve(path, roots)
    require(sha == expected and path[10:20].replace("-", "") == previous["day"]
            and previous["period"] < previous["day"] < "20201130", "Different publication")
    a, b = [identify(opening(file, order, pages), previous["code"], previous["period"])
            for order in ("-layout", "-raw")]
    require(previous["caption"] == a["original"] and (pages != 10 or previous["identifier"] == a["printed"]),
            "Unexpected period or stock code")
    return dict(layout=a, raw=b, digest=sha, verdict=decision(a, b, previous))


def introductions(base, history, docs, uses, weak):
    roots = stores(base)
    previous = load(base / FOLDER / "covers", COVER_FILE)["readings"]
    ids, index = history["identities"], names_index(history["identities"])
    extra, covers, baseline = set(), {}, {}
    for path, rows in sorted(uses.items()):
        sub = ids[path]
        item = docs[path]
        require([sub[k] for k in ("code", "day", "period", "status")] ==
                [item[k] for k in ("code", "day", "period", "title")]
                and item["source"] == history["documents"][path]["digest"], "Different issuer registration")
        intro = read(path, roots, sub, item["source"], 2)
        require((path not in previous or previous[path] == intro)
                and (path in weak or intro["verdict"] not in VETO), "Changed earlier cover evidence")
        covers[path] = intro
        if path not in weak:
            continue
        baseline[path] = [list(match(path, day, ids, index)) for _, day, _, _ in rows]
        if baseline[path][0][0] == "earlier":
            extra.update(p for date, fiscal, p in index[sub["company"]]
                         if date < sub["day"] and fiscal != sub["period"])
    extended = {p: read(p, roots, ids[p], history["documents"][p]["digest"], 10) for p in sorted(weak | extra)}
    require(pin(covers) == INTRO and pin(extended) == EXTENDED and len(extra) == 65
            and all(extended[p]["verdict"] == covers[p]["verdict"] for p in weak),
            "Different two-page or ten-page evidence")
    return previous | covers, extended, baseline, extra


def covered(item, gaps):
    low, high = start(item["day"]), item["day"]
    return all(code != item["code"] or end < low or begin >= high for code, begin, end in gaps)


def retained_directory(base, ids, weak):
    subjects = {p: ids[p] for p in sorted(weak) if ids[p]["status"] == "unmarked"}
    origins = tuple(dict.fromkeys((*ORIGINS, ADVANCED)))
    records, proofs, spans, gaps = schedule(base, subjects, origins=origins)
    choices = {p: earlier(v, list(records[v["code"]].values()))
               for p, v in subjects.items() if covered(v, gaps)}
    candidates = {}
    for p, group in choices.items():
        for v in group["chosen"]:
            require(v["period"] < ids[p]["period"] and candidates.setdefault(v["path"], v) == v,
                    "Ambiguous directory or non-prior filing")
    require(len(subjects) == 81 and len(choices) == 74 and len(candidates) == 226 and len(gaps) == 5
            and [pin(v) for v in (proofs, spans, choices, candidates)] == [HISTORY, SPANS, LINKS, REPORTS],
            "Changed historical coverage")
    return choices, candidates, gaps


def earlier_readings(base, ids, weak, covers, extended):
    old = retained(base, ORIGINAL)
    choices, candidates, gaps = retained_directory(base, ids, weak)
    original, _ = plan(base)
    common = choices.keys() & old["subjects"].keys()
    require(len(common) == 46 and all(choices[p] == original[p] for p in common), "Directory disagreement")
    roots = stores(base)
    available = {p: v for p, v in candidates.items() if resolve(p, roots)}
    new = anchors(base, {p: v for p, v in available.items() if p not in old["reports"]}, roots)
    require(pin(new) == NEW and len(available) == 148, "Changed local evidence")
    reports = old["reports"] | new
    _, _, selected = fixed(base)
    peer = read_covers(base, selected)
    shared = {p: peer[p] for p in candidates.keys() & peer.keys()}
    require(len(shared) == 16 and all(candidates[p] == selected[p] for p in shared)
            and all(shared[p]["sha"] == reports[p]["digest"] for p in shared.keys() & reports.keys()),
            "Different quantitative or duplicate receipt")
    names = map_names(ids, covers | extended, reports)
    prior = {p: verify_link(ids[p], extended[p], v, reports, names) for p, v in choices.items()}
    for p, doc in shared.items():
        for k in ("pdfium", "pypdf"):
            if doc[k] and doc[k]["legal"]:
                names[doc[k]["legal"]].add((doc["code"], selected[p]["organization"]))
    return choices, gaps, reports, shared, names, prior, old["subjects"]


def evidence(base):
    source = load(base / AREA / "readings", READING)
    pages = load(base / AREA / "pages", PAGES)
    history = reviewed(base)
    cases, uses, weak = assignments(pages["records"], source["docs"])
    covers, extended, baseline, extra = introductions(base, history, source["docs"], uses, weak)
    ids = history["identities"]
    group = earlier_readings(base, ids, weak, covers, extended)
    return cases, uses, weak, source, ids, extended, baseline, extra, group
