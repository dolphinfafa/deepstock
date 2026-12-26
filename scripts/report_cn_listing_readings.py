"""Check issuer codes, effective-date mentions and cited locations in the fixed public listing documents."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re
import unicodedata

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_listing_notices import AREA, PDFS, descriptions, receipt
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_listing_directory import intervals, schedule
from scripts.cn_prior_text import VERSIONS, cached, supplement
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_statement_evidence import require

RETAINED = "5d4d04864e19a67a3388af6fb2029f0c20532a7472a39b1230e8f56075c4f495"
ORIGINAL = "fea79f4d4e6a6e98d85880972065633435766a5041d392f4b5f3b05c105e8837"
WORDS = {
    "start": re.compile(r"\u6682\u505c(?:\u516c\u53f8|\u672c\u516c\u53f8|\u80a1\u7968|\u6211\u516c\u53f8|\u5176|\u672c\u516c\u53f8\u80a1\u7968|\u516c\u53f8\u80a1\u7968)?\u4e0a\u5e02|\u4e0a\u5e02(?:\u4ea4\u6613)?\u88ab\u6682\u505c"),
    "resumption": re.compile(r"\u6062\u590d(?:\u516c\u53f8|\u80a1\u7968|\u4e0a\u5e02\u4ea4\u6613\u8d44\u683c|\u672c\u516c\u53f8\u80a1\u7968|\u516c\u53f8\u80a1\u7968)?\u4e0a\u5e02|\u6062\u590d\u4ea4\u6613"),
    "delisting_trading": re.compile(r"\u9000\u5e02\u6574\u7406|\u6574\u7406\u671f|\u7ec8\u6b62\u4e0a\u5e02\u540e\u4ea4\u6613"),
    "delisting": re.compile(r"\u7ec8\u6b62\u4e0a\u5e02|\u6458\u724c|\u64a4\u9500\u4e0a\u5e02"),
}
DIGITS = str.maketrans("0123456789", "\u3007\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d")


def chinese(n):
    if n < 10:
        return str(n).translate(DIGITS)
    return (str(n // 10).translate(DIGITS) if n >= 20 else "") + "\u5341" + (chinese(n % 10) if n % 10 else "")


def literal(day):
    """Full calendar date only. A year or month in a separate column cannot supply a missing date."""
    d = date.fromisoformat(day)
    stamp = str(d.year).translate(DIGITS).replace("\u3007", "[\u96f6\u3007\u25cbO]")
    full = (stamp + "\u5e74" + chinese(d.month) + "\u6708" + chinese(d.day) + "\u65e5")
    numeric = rf"{d.year}\u5e740?{d.month}\u67080?{d.day}\u65e5"
    alternate = rf"{d.year}[./-]0?{d.month}[./-]0?{d.day}"
    return re.compile(rf"(?<!\d)(?:{numeric}|{full}|{alternate}(?!\d))")


def normalize(x):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", x))


def reading(pages, code, day, kind):
    """Do not infer the event from a date or a word. Preserve each occurrence for review."""
    pattern = literal(day)
    digits = re.compile(r"(?<!\d)" + re.escape(code) + r"(?!\d)")
    events, dates, near, topics, seen = [], [], [], [], []
    for pg, page in enumerate(pages, 1):
        if pg <= 3 and digits.search(page):
            seen.append(pg)
        locations = list(pattern.finditer(page))
        if not locations:
            continue
        dates.append(pg)
        if WORDS[kind].search(page):
            topics.append(pg)
        for match in locations:
            text = page[max(0, match.start()-72):match.end()+72]
            if WORDS[kind].search(text):
                near.append(pg)
                events.append([pg, match.start(), pin(text)])
    return dict(code=seen, dates=dates, topic=topics, near=sorted(set(near)), locations=events)


def available(file, sha, cache, refresh=False):
    source, version = cached(file, sha, cache, refresh=refresh)
    sets = {k: list(v) for k, v in source["pages"].items()}
    problems, extra = source["issues"], None
    if any(problems.values()):
        extra = supplement(file, source)
        if extra and extra["outcome"] == "expanded":
            sets["pypdf"] = extra["pages"]
    recovered = bool(extra and extra["outcome"] == "expanded")
    sizes = [len(p) for p in sets.values()]
    okay = (not any(problems.values()) or recovered) and sizes[0] == sizes[1] and sizes[0] > 0
    proof = dict(digest=sha, texts=version, issues=problems, supplement=extra.get("proof") if extra else None,
                 legacy=recovered, complete=okay, pages=max(sizes))
    return {k: [normalize(p) for p in v] for k, v in sets.items()}, proof


def roles(keys, windows, code, day):
    positions = set()
    for (i, role), (symbol, first, last) in windows.items():
        if code == symbol and first <= day <= last:
            if role in ("warm", "start"):
                positions.add((i, "start", keys[i][1]))
            else:
                positions.add((i, keys[i][3], keys[i][2]))
    require(positions, "Document outside every discovery interval")
    return sorted(positions)


def paper(code, day, versions, keys, windows):
    matches = {}
    for i, kind, effective in roles(keys, windows, code, day):
        first, second = [reading(versions[reader], code, effective, kind) for reader in ("pdfium", "pypdf")]
        common = {k: sorted(set(first[k]) & set(second[k])) for k in ("code", "dates", "topic", "near")}
        matches[str(i) + "/" + kind] = dict(day=day, effective=effective, pdfium=first, pypdf=second, common=common)
    return matches


def archive(base, host):
    root = base / AREA
    if host == "server":
        from scripts.report_cn_listing_inventory import sources
        files = json.loads((root / "retained.json").read_bytes())
        require(pin(files) == RETAINED and len(files) == 5, "Changed original document register")
        source = {path: resolve(path, sources(base)) for path in files}
        require(all(source.values()) and pin({p: pair[1] for p, pair in source.items()}) == ORIGINAL,
                "Different retained statements")
        return files, source, ORIGINAL
    require(host == "quantitative", "Unknown collection host")
    files = descriptions(root, "pdf")
    packet = json.loads((root / "manifests" / "pdf.json").read_bytes())
    require(pin(packet["records"]) == packet["receipts"] and packet["scope"] == PDFS
            and packet["verified"] == len(files) == len(packet["records"]) == 642 and not packet["failed"]
            and packet["holdout_locked"] and not packet["strategy_input_approved"] and not packet["returns_examined"],
            "Changed notice receipts")
    source = {}
    for path, desc in files.items():
        target, details = receipt(root, path, desc, "pdf")
        require(packet["records"][path] == details, "Changed original or collection time")
        source[path] = target, details[0]
    return files, source, packet["receipts"]


def report(base, host, cache, *, save=False, refresh=False, progress=False):
    keys = intervals()
    windows = schedule(keys)
    files, originals, ledger = archive(base, host)
    results, count = {}, Counter()
    for n, (name, (code, day, _)) in enumerate(sorted(files.items()), 1):
        versions, proof = available(*originals[name], cache, refresh)
        groups = paper(code, day, versions, keys, windows)
        results[name] = dict(code=code, day=day, proof=proof, mentions=groups)
        count["papers"] += 1
        count["pages"] += proof["pages"]
        count["complete"] += int(proof["complete"])
        count["legacy"] += int(proof["legacy"])
        count["unreadable"] += int(not all(any(v) for v in versions.values()))
        for field in ("code", "dates", "topic", "near"):
            count[field] += int(any(r["common"][field] for r in groups.values()))
        if progress and (n == 1 or n % 50 == 0 or n == len(files)):
            print(json.dumps(dict(count), sort_keys=True), flush=True)
    packet = dict(host=host, input=pin(files), receipts=ledger, versions=VERSIONS, records=results,
                  strategy_input_approved=False, returns_examined=False, holdout_locked=True)
    if save:
        persist(base / AREA / "readings", packet)
    return dict(host=host, proof=pin(packet), receipts=ledger, counts=count, holdout_locked=True,
                strategy_input_approved=False, returns_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--host", choices=("quantitative", "server"), required=True)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.host, args.cache, save=args.save, refresh=args.refresh,
                            progress=args.progress), sort_keys=True))
