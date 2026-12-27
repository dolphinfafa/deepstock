"""Audit statement scope and inherited captions in both native readings on the original PDF host."""
from __future__ import annotations

from collections import Counter
import gzip
import json
import re

from scripts.capture_cn_comparative_documents import INVENTORY, ROOT, manifest
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS, supplement
from scripts.cn_public_reports import resolve
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_advanced_evidence import LOCKS, pin, require
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_prior_readings import expanded


READERS = ("pdfium", "pypdf")
STATEMENTS = {"statement", "statement_pair", "dated_consolidated", "dated_four"}
PROFIT = "\u5229\u6da6\u8868"
SOLO = re.compile(r"(?:\u6bcd\u516c\u53f8|\u672c\u516c\u53f8|\u4e2a\u522b|\u5355\u4f53)(?:\u5e74\u521d(?:\u81f3|\u5230)\u62a5\u544a\u671f\u671f?\u672b|\u672c\u62a5\u544a\u671f)?\u5229\u6da6\u8868")
BOTH = re.compile(r"\u5408\u5e76(?:\u5e74\u521d(?:\u81f3|\u5230)\u62a5\u544a\u671f\u671f?\u672b|\u672c\u62a5\u544a\u671f)?\u5229\u6da6\u8868")
TOTAL = re.compile(r"\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8(?:\u80a1\u4e1c|\u6240\u6709\u8005|\u666e\u901a\u80a1\u80a1\u4e1c)\u7684?\u51c0\u5229\u6da6")
NOT_INCOME = re.compile(r"\u73b0\u91d1\u6d41\u91cf\u8868|\u8d44\u4ea7\u8d1f\u503a\u8868|\u80a1\u4e1c\u6743\u76ca\u53d8\u52a8\u8868|\u6240\u6709\u8005\u6743\u76ca\u53d8\u52a8\u8868")
OWNER = re.compile(r"\u5408\u5e76\u6570?\u6bcd\u516c\u53f8\u5408\u5e76\u6570?\u6bcd\u516c\u53f8")
CAUTIONS = {"solo", "late_solo_inherited", "late_group_inherited", "new_statement", "other_table", "no_title"}


def evidence(pages, page, line, *, blank_removed):
    require(0 < page <= len(pages), "Unknown statement page")
    rows = pages[page - 1].splitlines()
    if blank_removed:
        rows = [r for r in rows if r.strip()]
    require(0 < line <= len(rows), "Unverified position")
    before = rows[:line - 1]
    extra = [s for p in pages[max(0, page - 3):page - 1] for s in p.splitlines()]
    preceding = norm("".join((extra + before)[-185:]))
    own = norm("".join(before))
    tail = norm("".join(rows[line:]))
    last = preceding.rfind(PROFIT)
    statement = preceding[max(last - 13, 0):] if last >= 0 else ""
    inherited = PROFIT not in own
    flags = set()
    if not statement:
        flags.add("no_title")
    if inherited:
        flags.add("inherited")
    if SOLO.search(statement[:statement.find(PROFIT) + len(PROFIT)]):
        flags.add("solo")
    if NOT_INCOME.search(statement):
        flags.add("other_table")
    if inherited and TOTAL.search(statement):
        flags.add("earlier_owner")
    # A separate header introducing another table between the carried caption and this row is ambiguous.
    if inherited and ("\u7f16\u5236\u5355\u4f4d" in own or "\u9879\u76ee\u672c\u671f" in own or "\u5355\u4f4d:\u5143" in own):
        flags.add("new_statement")
    for tag, expression in (("solo", SOLO), ("group", BOTH)):
        if expression.search(tail):
            flags.add("late_" + tag + ("_inherited" if inherited else ""))
    kind = ("solo" if "solo" in flags else "consolidated" if BOTH.search(statement) else
            "combined" if OWNER.search(statement) else "unknown")
    return dict(flags=sorted(flags), caution=bool(flags & CAUTIONS), scope=kind,
                header=pin(statement), inherited=inherited)


def positions(row):
    for reader in READERS:
        for origin, values in (("native", row[reader]["cells"]),
                               ("layout", (row["physical"] or {}).get("readers", {}).get(reader, []))):
            for page, line, label, *terms in values:
                if label not in STATEMENTS:
                    continue
                require(terms and all(v is None or DIGEST.fullmatch(v) for v in terms), "Invalid amount digest")
                shared = row["common"] if origin == "native" else row["physical"]["common"]
                yield reader, origin, page, line, label, [page, label, *terms] in shared, terms


def load_text(path, row, cache, stores, supplemental):
    version = row["source"]
    require(DIGEST.fullmatch(version), "Invalid document fingerprint")
    record = json.loads(gzip.decompress((cache / (version + ".json.gz")).read_bytes()))
    item = record["data"]
    require(pin(item) == record["proof"] and item["source"] == version and item["readers"] == VERSIONS,
            "Original reader data changed")
    if supplemental:
        held = resolve(path, stores)
        require(held and held[1] == version, "Missing legacy PDF")
        extra = supplement(held[0], item)
        require(extra and extra["outcome"] == "expanded", "Legacy check no longer reproducible")
        item = dict(item, pages=dict(item["pages"], pypdf=extra["pages"]), issues=dict(item["issues"], pypdf=[]))
    require(pin(item) == row["proof"] and not any(item["issues"].values())
            and all(len(v) == row["pages"] for v in item["pages"].values()), "Different pages or damaged font map")
    return item


def examine(row, item):
    results = []
    for reader, origin, page, line, label, shared, terms in positions(row):
        clean = label == "statement_pair" and origin == "native"
        check = evidence(item["pages"][reader], page, line, blank_removed=clean)
        results.append(dict(reader=reader, origin=origin, page=page, line=line, label=label, shared=shared,
                            values=terms, **check))
    for origin in ("native", "layout"):
        pairs = [{(r["page"], r["label"], *r["values"]) for r in results if r["reader"] == name
                  and r["origin"] == origin and r["shared"]} for name in READERS]
        require(pairs[0] == pairs[1], "One-sided common position")
    return results


def audit(packet, cache, stores, *, progress=False):
    out = {}
    require(packet["records"].keys() == packet["ledger"].keys() and packet["versions"] == VERSIONS
            and pin({p: v["proof"] for p, v in packet["records"].items()}) == packet["texts"], "Different positions")
    for i, (path, row) in enumerate(sorted(expanded(packet).items()), 1):
        require(packet["ledger"][path][0] == row["source"], "Conflicting text and original bytes")
        if row["complete"] and any(positions(row)):
            secondary = packet["secondary"].get(path, {}).get("outcome") == "expanded"
            results = examine(row, load_text(path, row, cache, stores, secondary))
            out[path] = dict(code=row["code"], period=row["period"], source=row["source"], reading=pin(row),
                             statements=results, legacy=secondary)
        if progress and i % 500 == 0:
            print(json.dumps(dict(processed=i, reviewed=len(out))), flush=True)
    return out


def counts(files):
    entries = list(files.values())
    rows = [r for v in entries for r in v["statements"]]
    return dict(files=len(files), positions=len(rows), flags=Counter(x for r in rows for x in r["flags"]),
                scopes=Counter(r["scope"] for r in rows),
                carried=sum(any(r["inherited"] for r in f["statements"]) for f in entries),
                questioned=sum(any(r["caution"] for r in f["statements"]) for f in entries),
                shared=sum(any(r["caution"] and r["shared"] for r in f["statements"]) for f in entries),
                shared_solo=sum(any(r["shared"] and r["scope"] == "solo" for r in f["statements"]) for f in entries))


def review(base, scope, cache, proof, stores, *, progress=False):
    source = manifest(base, scope)
    require(DIGEST.fullmatch(proof), "Invalid reading key")
    data = open_register(base / ROOT / "readings", proof)
    require(source.keys() == data["records"].keys() and data["source"] == INVENTORY[scope][-1]
            and data["host"] == ("server" if scope == "server" else "quantitative"), "Different register")
    entries = audit(data, cache, stores, progress=progress)
    return dict(records=entries, scope=scope, archive=proof, examined=len(source), provider_values_used=False, **LOCKS)
