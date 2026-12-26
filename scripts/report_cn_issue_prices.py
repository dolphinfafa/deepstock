"""Issuer evidence for listing dates and prices in the fixed C1 development population."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import re

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_document_ocr import page_rows
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_first_listings import ISSUES
from scripts.report_cn_interim_comparisons import check_entry, extract, norm
from scripts.report_cn_issue_directory import RELISTED, WITHDRAWN, report as inventory, reuse, selection
from scripts.report_cn_issue_offers import SCANS, SECOND, images, pick, read, report as offers
from scripts.report_cn_native_amounts import body
from scripts.report_cn_statement_evidence import require

WHEN = re.compile(r"(?<![HB\u53ef])(?:\u80a1\u7968|A\u80a1|\u672c\u6b21)?\u4e0a\u5e02(?:\u4ea4\u6613)?(?:\u65f6\u95f4|\u65e5\u671f|\u65e5)(?:\u4e3a|\u662f)?[:\u4e3a]?"
                  r"(20(?:1\d|20))\u5e74([01]?\d)\u6708([0-3]?\d)\u65e5")
DETAIL = re.compile(r"((?:\u6bcf\u80a1|\u672c\u6b21|\u65b0\u80a1)?(?:\u80a1\u7968)?\u53d1\u884c\u4ef7(?:\u683c)?(?:\u4e3a|\u662f|\u786e\u5b9a\u4e3a)?[:\u4e3a]?(?:\u4eba\u6c11\u5e01|RMB)?)"
                    r"([0-9]{1,3}(?:\.[0-9]{1,2})?)\u5143(/\u80a1|\u6bcf\u80a1|\u4eba\u6c11\u5e01|[\u3002,;])?")
ANNOUNCE = re.compile(r"(20(?:1\d|20))\u5e74([01]?\d)\u6708([0-3]?\d)\u65e5(?:\u8d77)?(?:\u5728)?(?:\u4e0a\u6d77|\u6df1\u5733)\u8bc1\u5238\u4ea4\u6613\u6240"
                      r"(?:\u4e2d\u5c0f\u4f01\u4e1a\u677f|\u4e2d\u5c0f\u677f|\u4e3b\u677f)?(?:\u6302\u724c)?(?:\u91cd\u65b0)?\u4e0a\u5e02")
FIRST_TRADE = re.compile(r"(?:\u80a1\u7968\u5c06\u4e8e|\u81ea|\u80a1\u4efd\u5c06\u4e8e|\u5c06\u4e8e)(20(?:1\d|20))\u5e74([01]?\d)\u6708([0-3]?\d)\u65e5\u8d77\u4e0a\u5e02\u4ea4\u6613")
CODES = re.compile(r"(?:A\u80a1|\u80a1\u7968|\u8bc1\u5238|\u516c\u53f8)(?:A\u80a1|\u80a1\u7968|\u4ea4\u6613)?\u4ee3\u7801(?:\u4e3a|\u662f)?[:\u4e3a]?(?:[\u201c\"(])?"
                   r"\s*([0-9]{6})(?![0-9])")
IPO = re.compile(r"\u9996\u6b21(?:\u516c\u5f00)?\u53d1\u884c(?:\u4eba\u6c11\u5e01\u666e\u901a\u80a1|A\u80a1)?\u80a1\u7968")


def term_of(title, code):
    label = norm(title)
    if "\u5df2\u53d6\u6d88" in label:
        return "cancelled"
    if "\u66f4\u6b63" in label or "\u8865\u5145" in label:
        return "supplement"
    if "\u6458\u8981" in label:
        return "summary"
    if "\u5206\u7acb" in label:
        return "separation"
    if "\u5438\u6536\u5408\u5e76" in label:
        return "merger"
    if "\u91cd\u65b0\u4e0a\u5e02" in label:
        return "relisting"
    if code == "601200" and label == "\u80a1\u7968\u4e0a\u5e02\u516c\u544a\u4e66":
        return "merger_separation"
    if IPO.search(label):
        return "ipo"
    return "other"


def calendar(y, m, d):
    return date(int(y), int(m), int(d)).strftime("%Y%m%d")


def title_record(pages, code):
    identifiers, dates, prices, trading = [], [], [], []
    for n, raw in enumerate(pages, 1):
        text = norm(raw)
        blocks = "\n".join(norm(line) for line in raw.splitlines())
        for hit in CODES.finditer(blocks):
            if hit[1] == code:
                identifiers.append([n, hit.start()])
        for hit in WHEN.finditer(text):
            dates.append([n, hit.start(), calendar(*hit.groups())])
        for hit in [*ANNOUNCE.finditer(text), *FIRST_TRADE.finditer(text)]:
            trading.append([n, hit.start(), calendar(*hit.groups())])
        for hit in DETAIL.finditer(text):
            prefix = text[max(hit.start() - 8, 0):hit.start()]
            if re.search(r"H\u80a1|B\u80a1|\u503a\u5238|\u539f\u53d1\u884c|\u521d\u6b65|\u5047\u8bbe|\u6700\u4f4e|\u4e0d\u4f4e\u4e8e|\u6700\u9ad8|\u4e0d\u8d85\u8fc7|\u4e0b\u9650|\u4e0a\u9650", prefix):
                continue
            unit = hit[3] in ("/\u80a1", "\u6bcf\u80a1") or "\u6bcf\u80a1" in hit[1]
            price = Decimal(hit[2]) * 100
            if price > 0 and int(price) == price:
                prices.append([n, hit.start(), str(int(price)), unit])
    start = norm("".join(pages[:4]))
    return dict(code=identifiers, dates=dates, prices=prices, trading=trading, first=bool(IPO.search(start)),
                separation="\u5206\u7acb" in start, merger="\u5438\u6536\u5408\u5e76" in start, listed="\u91cd\u65b0\u4e0a\u5e02" in start,
                plain_code=bool(re.search(r"(?<!\d)" + code + r"(?!\d)", start)), readable=bool(start))


def support(info, day, amount):
    events = {r[2] for r in info["dates"] + info["trading"]}
    money = {int(r[2]) for r in info["prices"]}
    units = {int(r[2]) for r in info["prices"] if r[3]}
    return dict(date="aligned" if events == {day} else "none" if not events else "other",
                amount="multiple" if len(money) > 1 else "none" if not money else
                "unit" if not units else "unknown" if amount is None else "equal" if money == {amount} else "different",
                identifier=bool(info["code"]), first=info["first"])


KINDS = ("ipo", "merger", "separation", "merger_separation", "relisting", "cancelled")
REPLACED = {"002637", "002686", "002711", "002716"}


def main_records(companies, main, follow):
    result = {}
    for c in sorted(companies):
        if c in RELISTED:
            rows = [r for r in follow[c] if norm(r[2]) in ("\u5173\u4e8e\u516c\u53f8\u80a1\u7968\u91cd\u65b0\u4e0a\u5e02\u7684\u516c\u544a", "\u5173\u4e8e\u80a1\u7968\u91cd\u65b0\u4e0a\u5e02\u7684\u516c\u544a",
                                                         "\u5173\u4e8e\u516c\u53f8\u80a1\u7968\u91cd\u65b0\u4e0a\u5e02\u7684\u63d0\u793a\u6027\u516c\u544a", "\u5173\u4e8e\u80a1\u7968\u91cd\u65b0\u4e0a\u5e02\u7684\u63d0\u793a\u6027\u516c\u544a")]
        else:
            rows = [r for r in main["issuers"][c] if term_of(r[2], c) in KINDS
                    and (c in WITHDRAWN or term_of(r[2], c) != "cancelled")]
        types = {term_of(r[2], c) for r in rows}
        require(len(rows) == (2 if c in RELISTED or c == "601777" else 1) and len(types) == 1,
                "Changed listing roles or duplicates")
        term = types.pop()
        require((term == "cancelled") == (c in WITHDRAWN) and (term == "relisting") == (c in RELISTED),
                "Incorrect role of a withdrawn or relisted stock")
        result[c] = dict(kind=term, versions=[r[1] for r in rows], updated=c in REPLACED)
    return result


def render(folder, key, total):
    return ["\n".join("".join(w[-1] for w in line) for line in page_rows(folder, key, n))
            for n in range(1, total + 1)]


def transaction(kind, a):
    if kind == "merger":
        return a["merger"]
    if kind == "separation":
        return a["separation"]
    if kind == "merger_separation":
        return a["merger"] and a["separation"]
    return a["listed"] if kind == "relisting" else a["first"]


def classify(kind, views, company):
    """Distinguish IPO prices from share exchanges and company separations."""
    day, expected = company["day"], company["issue_fen"]
    require(bool(views) and kind in KINDS, "Missing listing view or unknown role")
    times = [{x[2] for x in v["dates"] + v["trading"]} for v in views]
    amounts = [{int(x[2]) for x in v["prices"]} for v in views]
    unambiguous = [bool(v["prices"] and any(x[3] for x in v["prices"])) for v in views]
    all_values = set().union(*amounts)
    combined = set().union(*times)
    proof = ("conflict" if combined - {day} else "both" if all(ts == {day} for ts in times)
             else "single" if combined else "missing")
    if kind not in ("ipo", "cancelled"):
        price = "special"
    elif not all_values:
        price = "missing"
    elif len(all_values) > 1:
        price = "different_values"
    elif not any(unambiguous):
        price = "missing_unit"
    elif expected is not None and all_values != {expected}:
        price = "different"
    elif not all(unambiguous):
        price = "one_reading"
    else:
        price = "agree" if expected is not None else "issuer_only"
    ids = [bool(r["code"]) for r in views]
    roles = [transaction(kind, a) for a in views]
    return dict(date=proof, amount=price, identifier="both" if all(ids) else "single" if any(ids) else "missing",
                role="both" if all(roles) else "single" if any(roles) else "missing",
                full=bool(proof == "both" and all(ids) and all(roles) and price in ("agree", "issuer_only", "special")
                          and kind != "cancelled"))


def read_one(root, sources, entry, *, scan=False):
    path, c = entry[1], entry[0]
    file, sha = resolve(path, sources)
    key = Path(path).stem
    given = [title_record(reader(file), c) for reader in (extract, body)]
    result = dict(digest=sha, publication=check_entry(entry[:4], c), native=given)
    if key in SCANS:
        require(scan, "Missing original listing scan")
        result["raster"] = [title_record(render(root / kind, key, SCANS[key]), c)
                            for kind in ("ocr", "ocr-extra")]
    elif key in SECOND:
        require(scan, "Missing secondary rendering")
        result["additional"] = title_record(render(root / "ocr-extra", key, SECOND[key]), c)
    return result


def materials(base, companies, main, follow, selected, extra, progress):
    root = base / ISSUES / "listings"
    sources = reuse(base) + [root, root / "additional"]
    groups = main_records(companies, main, follow)
    merged = dict(selected)
    for path, r in extra.items():
        require(merged.setdefault(path, r) == r, "Changed offering paper")
    reports = {}
    for path, r in merged.items():
        reports[path] = read_one(root, sources, r, scan=True)
        if progress and len(reports) % 50 == 0:
            print(json.dumps(dict(verified=len(reports), selected=len(merged))), flush=True)
    require(len(reports) == 451, "Unverified document population")
    return groups, reports


def assessment(companies, groups, reports):
    rows = []
    for c, group in groups.items():
        kind = group["kind"]
        paths = group["versions"]
        files = [reports[p] for p in paths]
        if c == "601777":
            require(len({f["digest"] for f in files}) == 1, "Divergent duplicated listing documents")
        origin = "ocr" if any("raster" in f for f in files) else "native"
        views = [v for f in files for v in f.get("raster", f["native"])]
        row = classify(kind, views, companies[c])
        days = [v["publication"] for v in files]
        day = companies[c]["day"]
        require(max(days) <= day, "Later issuer publication")
        rows.append(dict(code=c, day=day, origin=origin, earlier=any(d < day for d in days),
                         same_day=day in days, supplied=companies[c]["state"],
                         outside=companies[c]["direction"] != "inside", **group, **row))
    return rows


def offering(companies, extra, reports):
    groups = defaultdict(list)
    for path, entry in extra.items():
        c = entry[0]
        doc = reports[path]
        views = doc["native"]
        offer = classify("ipo", views, companies[c])["amount"]
        status = None
        if "additional" in doc:
            x = doc["additional"]
            status = support(x, companies[c]["day"], companies[c]["issue_fen"])["amount"]
        groups[c].append(dict(path=path, native=offer, ocr=status))
    return groups


def profile(rows):
    return dict(issuers=len(rows), kinds=Counter(r["kind"] for r in rows), before=sum(r["earlier"] for r in rows),
                on=sum(r["same_day"] for r in rows), dates=Counter(r["date"] for r in rows),
                identifiers=Counter(r["identifier"] for r in rows), amounts=Counter(r["amount"] for r in rows),
                roles=Counter(r["role"] for r in rows), full=sum(r["full"] for r in rows),
                current_unmarked=sum(r["full"] and not r["updated"] for r in rows))


def development(base, *, progress=False):
    packets = inventory(base)
    supplements = offers(base)
    first = images(base)
    second = images(base, alternate=True)
    companies, main, prior, follow, _, selected, _ = selection(base)
    _, batches, _, _ = read(base)
    extra = pick(batches)
    groups, files = materials(base, companies, main, follow, selected, extra, progress)
    rows = assessment(companies, groups, files)
    offerings = offering(companies, extra, files)
    return dict(originals=packets["inventory"], supplements=supplements["receipts"],
                scans=[first["proof"], second["proof"]], rows=rows, files=files, offers=offerings,
                strategy_input_approved=False, outcomes_examined=False, holdout_locked=True)


def report(base, *, save=False, progress=False):
    data = development(base, progress=progress)
    rows = data["rows"]
    if save:
        persist(base / ISSUES / "review", data)
    return dict(all=profile(rows), missing=profile([r for r in rows if r["supplied"] != "exact"]),
                outside=profile([r for r in rows if r["outside"]]),
                native_ipo=profile([r for r in rows if r["kind"] == "ipo" and r["origin"] == "native"]),
                scanned_ipo=profile([r for r in rows if r["kind"] == "ipo" and r["origin"] == "ocr"]),
                reviewed=len(data["files"]), companion=len(data["offers"]),
                extra_native=sum(any(x["native"] == "agree" for x in docs) for docs in data["offers"].values()),
                extra_ocr=sum(any(x["ocr"] == "equal" for x in docs) for docs in data["offers"].values()),
                digest=pin(data), strategy_input_approved=False, outcomes_examined=False, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save, progress=args.progress), sort_keys=True))
