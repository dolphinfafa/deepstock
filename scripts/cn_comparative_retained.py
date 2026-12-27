"""Replay historical issuer directories and earlier identity covers without a network operation or amount comparison."""
from __future__ import annotations

from collections import Counter, defaultdict

from deepstock.research.portfolio.adapters.cn import CODE_CHANGES
from scripts import cn_advanced_identity as advanced
from scripts import cn_preceding_identity as preceding
from scripts import report_cn_preceding_names as original
from scripts.cn_advanced_directory import ordinal, ranges
from scripts.cn_comparative_day import ALIAS, DIRECTORY, supplement, supported
from scripts.cn_comparative_directory import ROOT, TRANS_DAY, historical_coverage, inventory
from scripts.cn_comparative_fields import READERS, expanded, link, open_register, pin, require
from scripts.cn_contemporary_directory import classify, earlier, start
from scripts.cn_prior_fields import company
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_advanced_names import read_covers
from scripts.report_cn_interim_comparisons import check_entry
from scripts.report_cn_prior_links import check


SPECIAL = {"601313", "601360"} | {k[:6] for k in CODE_CHANGES} | {r[0][:6] for r in CODE_CHANGES.values()}
ARCHIVE = "6c29ad54f09536e3e114d77d3f898f6dd38f31e5ad9aaf2aaea61a484e7ac213"
HELD = "af64cc30f77fb12cd8b85e97e0760be04cecf6d4f5a615ec2d72a2888c434765"


def cover_sets(base):
    subjects, choices, chosen, pages, entries = advanced.directory(base)
    require([pin(v) for v in (pages, entries, choices, chosen)] ==
            [advanced.PAGES, advanced.POSTINGS, advanced.SELECTION, advanced.CANDIDATES],
            "Changed advanced directory or identity selection")
    others, _, selected, _, extra = preceding.request_directory(base)
    first = read_covers(base, chosen)
    shared = original.overlap(chosen, first, selected)
    second = read_covers(base, selected, folder=original.NAMES, receipts=original.RECEIPTS,
                         inventory=original.INVENTORY, shared=shared)
    for key in chosen.keys() & selected.keys():
        require(chosen[key] == selected[key], "Contradictory identity on an earlier cover")
    held = {**first, **second}
    require(len(held) == 1658 and pin(held) == HELD, "Changed complete set of retained earlier covers")
    return [(subjects, entries), (others, extra)], {**chosen, **selected}, held


def merge(known, windows, listings, retained, catalog):
    for people, extra in retained:
        active = {p: s for p, s in people.items() if s["title"] == "unmarked"}
        days, issuers = advanced.target_days(active)
        require(days.keys() == issuers.keys() == extra.keys(), "Missing earlier directory")
        for code, span in days.items():
            org = issuers[code]
            require(known.setdefault(code, org) == org, "Different contemporary organization")
            windows.setdefault(code, set()).update(span)
            entries = listings.setdefault(code, {})
            for p, row in extra[code].items():
                require(row[1] == p and row[5] == org and ordinal(check_entry(row[:4], code)) in span
                        and entries.setdefault(p, row) == row, "Conflicting prior or current directory")
    for path, item in catalog.items():
        code = item["code"]
        row = listings[code][path]
        require(classify(row) == (item["period"], item["role"], True)
                and check_entry(row[:4], code) == item["day"]
                and row[4] == item["kb"] and row[5] == item["organization"] == known[code],
                "Wrong cover category, date or organization")


def archives(base):
    _, roll, known, _, _, _ = inventory(base)
    _, other, listings, alias, _ = supplement(base)
    require(roll == other and pin(listings) == DIRECTORY and ALIAS not in known and "601313" not in known,
            "Changed comparative directory")
    known[ALIAS] = supported(alias)
    known["601313"] = known["601360"]
    days = historical_coverage(roll)
    days["601313"] = {v for v in days["601360"] if v < ordinal(TRANS_DAY)}
    days["601360"].difference_update(days["601313"])
    require(days.keys() == known.keys() == listings.keys(), "Missing historical identity")
    for code, group in listings.items():
        for p, r in group.items():
            require(r[1] == p and r[5] == known[code] and ordinal(check_entry(r[:4], code)) in days[code],
                    "Changed original company, report or date")
    retained, catalog, covers = cover_sets(base)
    prior_days = {k: set(v) for k, v in days.items()}
    merge(known, days, listings, retained, catalog)
    intervals = {c: [list(v) for v in ranges(d)] for c, d in days.items()}
    meta = dict(organizations=pin(known), disclosed=pin(listings), covers=HELD, subjects=pin(catalog),
                intervals=pin(intervals), entries=sum(map(len, listings.values())), candidates=len(catalog),
                covered_days=sum(map(len, days.values())), original_days=sum(map(len, prior_days.values())))
    return known, days, listings, catalog, covers, meta


def record_names(base, fields, known, catalog, covers):
    """Include rejected spellings and earlier conflicts in the ambiguity test, never as positive anchors."""
    aliases = defaultdict(set)
    original = {}
    papers = fields["records"]
    link(papers)
    for scope, (key, proof) in fields["sources"].items():
        packet = open_register(base / ROOT / "readings", key)
        require(pin(packet["ledger"]) == proof, "Changed filing receipts")
        for path, entry in expanded(packet).items():
            row = papers[path]
            require(path not in original and row["source_record"] == pin(entry) and entry["code"] == row["code"]
                    and entry["period"] == row["period"] and entry["complete"] == row["complete"],
                    "Changed cover, issuer or fiscal period")
            docs = [entry[k]["identity"] for k in READERS]
            status = "name_only" if row["publisher"] == "earlier" else row["publisher"]
            require(company(*docs) == (status, row["legal"]) == (entry["status"], entry["name"]),
                    "Different issuer decision")
            original[path] = dict(status=status, scope=scope, proofs=[pin(v) for v in docs])
            for doc in docs:
                if doc and doc["legal"]:
                    aliases[doc["legal"]].add((entry["code"], known[entry["code"]]))
    require(original.keys() == papers.keys(), "Missing original name decision")
    for p, item in covers.items():
        key = catalog[p]["code"], catalog[p]["organization"]
        if p in papers:
            require(papers[p]["source"] == item["sha"] and catalog[p]["role"] == "full"
                    and papers[p]["period"] == item["period"] and item["code"] == papers[p]["code"],
                    "Earlier summary or wrong document occupies a full filing")
        for engine in READERS:
            if item[engine] and item[engine]["legal"]:
                aliases[item[engine]["legal"]].add(key)
    return original, aliases


def audited_links(papers, names):
    link(papers)
    out = {}
    for path, row in papers.items():
        if row["publisher"] != "earlier":
            continue
        recent = [k for k in row["anchors"] if start(row["stamp"]) <= papers[k]["stamp"]]
        out[path] = dict(support=row["anchors"], recent=recent, periods=sorted({papers[k]["period"]
                         for k in row["anchors"]}), issuers=len(names[row["legal"]]), special=row["code"] in SPECIAL)
    return out


def evaluate(row, known, days, listings, catalog, covers, aliases):
    """Allow only eligible, previously retained direct covers. Preserve the exact reason for every exclusion."""
    code, period, stamp, name = [row[k] for k in ("code", "period", "stamp", "legal")]
    require(row["publisher"] == "name_only" and not row["anchors"] and DIGEST.fullmatch(name)
            and (code, known[code]) in aliases[name] and period < stamp, "Different name-only subject")
    target = dict(code=code, period=period, day=stamp, name=name, title=row["label"],
                  organization=known[code], org=known[code], status="name_only", supports=[])
    wanted = set(range(ordinal(start(stamp)), ordinal(stamp)))
    uncovered = wanted - days[code]
    gaps = [list(pair) for pair in ranges(uncovered)]
    special = code in SPECIAL
    base = dict(code=code, period=period, day=stamp, title=row["label"], aliases=len(aliases[name]), special=special,
                days=len(wanted), absent=len(uncovered), gaps=gaps)
    if not row["complete"] or row["label"] != "unmarked" or special:
        reason = "incomplete" if not row["complete"] else "marked" if row["label"] != "unmarked" else "transition"
        return dict(base, result=reason, supports=[])
    before, excluded = [], Counter()
    for path, entry in sorted(listings[code].items()):
        label = classify(entry)
        if not label:
            continue
        earlier_period, _, _ = label
        d = check_entry(entry[:4], code)
        if d == stamp:
            excluded["same_day"] += 1
        if not start(stamp) <= d < stamp:
            continue
        if earlier_period >= period:
            excluded["not_prior_period"] += 1
        elif earlier_period >= d:
            excluded["not_prior_to_release"] += 1
        else:
            before.append(entry)
    choices = earlier(target, before)
    for offer in choices["chosen"]:
        p = offer["path"]
        require(p not in covers or catalog[p] == offer, "Wrong retained earlier document")
    view = dict(status="name_only", name=name, complete=True)
    review = check(target, view, choices, covers, aliases)
    require(all(covers[p]["valid"] and covers[p]["status"] == "direct" and covers[p]["name"] == name
                and covers[p]["complete"] and covers[p]["printed"] for p in review["supports"]),
            "Unconfirmed earlier printed issuer")
    if uncovered:
        state = "partial_directory" if len(uncovered) < len(wanted) else "uncovered"
    elif review["source"] == "ambiguous_name":
        state = "ambiguous_name"
    elif review["conflicts"] or choices["warnings"]:
        state = "conflict"
    elif review["supports"]:
        state = "supported"
    elif not choices["chosen"]:
        state = "no_eligible"
    elif review["missing"]:
        state = "missing_cover"
    else:
        state = "not_direct"
    return dict(base, result=state, reviewed=len(before), excluded=dict(excluded), choices=choices, evidence=review,
                supports=review["supports"] if state == "supported" else [])


def review(base, fields):
    known, days, listings, catalog, covers, meta = archives(base)
    require(pin(meta) == ARCHIVE, "Different combined issuer windows")
    require(not fields["provider_values_used"] and not fields["input_changes"], "Financial review is separate")
    original, aliases = record_names(base, fields, known, catalog, covers)
    papers = fields["records"]
    existing = audited_links(papers, aliases)
    results = {path: evaluate(row, known, days, listings, catalog, covers, aliases)
               for path, row in sorted(papers.items()) if row["publisher"] == "name_only"}
    names = {k: [list(p) for p in sorted(v)] for k, v in aliases.items()}
    return dict(subjects=results, existing=existing, original=pin(original), names=pin(names),
                aliases=Counter(str(len(v)) for v in names.values()), fields=pin(fields), examined=len(papers),
                catalog=meta, earlier=ARCHIVE)


def describe(packet):
    rows = list(packet["subjects"].values())
    new = [r for r in rows if r["supports"]]
    checked = [r for r in rows if "choices" in r]
    old = list(packet["existing"].values())
    return dict(examined=packet["examined"], earlier=len(old), multiple=sum(len(v["periods"]) > 1 for v in old),
                older_only=sum(not v["recent"] for v in old), multi_code=sum(v["issuers"] > 1 for v in old),
                transition=sum(v["special"] for v in old), subjects=len(rows), checked=len(checked),
                companies=len({r["code"] for r in checked}), complete=sum(not r["absent"] for r in checked),
                incomplete=sum(0 < r["absent"] < r["days"] for r in checked),
                excluded=sum((Counter(r["excluded"]) for r in checked), Counter()),
                selected=len({u["path"] for r in checked for u in r["choices"]["chosen"]}),
                missing=len({p for r in checked for p in r["evidence"]["missing"]}),
                available=sum(bool(r["evidence"]["supports"]) for r in checked),
                states=Counter(r["result"] for r in rows), positive=len(new),
                distinct=len({p for r in new for p in r["supports"]}),
                direct=Counter(r["evidence"]["source"] for r in new))
