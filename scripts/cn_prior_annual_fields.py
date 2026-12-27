"""Read annual earnings and separately printed quarterly amounts without consulting supplier values."""
from __future__ import annotations

from collections import Counter
from itertools import accumulate
import re
import unicodedata

from scripts.cn_contemporary_covers import identify
from scripts.cn_prior_fields import PROFIT, TRANS, amounts, company
from scripts.report_cn_correction_evidence import MONEY, amount, pin
from scripts.report_cn_interim_comparisons import CNY, NEGATIVE, SUBJECT, headers, norm, parent
from scripts.report_cn_statement_evidence import require

OTHER = re.compile(r"(?:\u4e07|\u767e\u4e07|\u5343|\u4ebf|\u7f8e|\u6e2f|\u97e9|\u65e5|\u6b27)\u5143|\u6a21\u62df|\u5907\u8003|\u9884\u6d4b|\u9884\u8ba1|\u5047\u8bbe|\u6263\u975e|\u91cd\u7ec4\u524d|\u5408\u5e76\u524d|\u6bcd\u516c\u53f8\u5229\u6da6\u8868")
PERIODS = re.compile(r"\u7b2c?\u4e00\u5b63\u5ea6(?:\(1[-\u81f3~]3\u6708\u4efd?\))?\u7b2c?\u4e8c\u5b63\u5ea6(?:\(4[-\u81f3~]6\u6708\u4efd?\))?"
                     r"\u7b2c?\u4e09\u5b63\u5ea6(?:\(7[-\u81f3~]9\u6708\u4efd?\))?\u7b2c?\u56db\u5b63\u5ea6(?:\(10[-\u81f3~]12\u6708\u4efd?\))?")
DAMAGE = re.compile(r"[\u02c9\u00af\ufe4f\ufe58\u2015\u2013\u2014]\s*[0-9]")
OUTSIDE = re.compile(r"\u8d44\u4ea7\u8d1f\u503a\u8868|\u73b0\u91d1\u6d41\u91cf\u8868|\u6240\u6709\u8005\u6743\u76ca\u53d8\u52a8\u8868|\u80a1\u4e1c\u6743\u76ca\u53d8\u52a8\u8868|\u5206\u90e8\u62a5\u544a|\u8d22\u52a1\u62a5\u8868\u9644\u6ce8")


def signed(line):
    """Reject truncation, detached signs and ambiguous grouping. Hash all integer-fen values before export."""
    if DAMAGE.search(line):
        return []
    clean = unicodedata.normalize("NFKC", line).translate(TRANS)
    verified = amounts(clean)
    if not verified:
        return []
    raw = [(-1 if v[1] else 1) * int(v[2].replace(",", "") + v[3]) for v in MONEY.finditer(clean)]
    require([amount(v) for v in raw] == verified, "Signed annual fields disagree")
    return raw


def four(head, line, values):
    if len(values) != 4 or "%" in norm(line) or "\uff05" in line:
        return
    compact = head.replace("\u2014", "-").replace("\u2013", "-")
    match = PERIODS.search(compact)
    if not match or not CNY.search(compact) or OTHER.search(compact):
        return
    if re.search("\u7d2f\u8ba1|\u5e74\u521d|1[-\u81f3~](?:6|9|12)\u6708|\u6bd4\u4e0a\u5e74|\u540c\u6bd4|\u73af\u6bd4", compact[max(0, match.start() - 40):]):
        return
    if ("\u5206\u5b63\u5ea6" not in compact and "4-6\u6708" not in compact
            and not all(s in compact for s in ("1\u81f33\u6708", "4\u81f36\u6708", "7\u81f39\u6708", "10\u81f312\u6708"))):
        return
    clean = unicodedata.normalize("NFKC", line).translate(TRANS)
    if re.search(r"[0-9]|[()\-+]", MONEY.sub("", clean)):
        return
    return [*[amount(v) for v in values], *[amount(v) for v in accumulate(values)]]


def narrative(line):
    """Exclude prose with more than one concept, including revenue before the parent label."""
    text = unicodedata.normalize("NFKC", line).translate(TRANS)
    first = MONEY.search(text)
    if not first:
        return False
    return bool(SUBJECT.search(norm(text[first.end():])) or "\u5143," in norm(text) or "\u3002" in text
                or "\u5b9e\u73b0" in text or "\u5f52\u5c5e" in text[first.end():])


def annual(statement, recent, line, values, period, page, *, first_pass=False):
    if not first_pass and narrative(line):
        return
    year = int(period[:4])
    previous = year - 1
    if len(values) < 2:
        return
    header = statement[:230]
    dated = re.search(fr"{year}\u5e74(?:\u5ea6)?{previous}\u5e74", header)
    titles = re.search(r"(?:\u672c\u671f|\u672c\u5e74|\u672c\u5e74\u5ea6)(?:\u53d1\u751f\u989d|\u91d1\u989d)?(?:\u4e0a\u671f|\u4e0a\u5e74|\u4e0a\u5e74\u5ea6)(?:\u53d1\u751f\u989d|\u91d1\u989d)?", header)
    if (len(values) == 2 and "\u5408\u5e76\u5229\u6da6\u8868" in header and CNY.search(header)
            and not OTHER.search(header) and not OUTSIDE.search(statement) and (dated or titles)
            and not re.search(r"\u7b2c[\u4e00\u4e8c\u4e09\u56db]\u5b63\u5ea6|\u534a\u5e74|1[-\u81f3](?:3|6|9)\u6708", header)):
        return "statement", amount(values[0])
    if (page > 24 or not CNY.search(recent + norm(line)) or OTHER.search(recent[-210:] + norm(line))
            or "\u5206\u5b63\u5ea6" in recent or "\u7b2c\u4e00\u5b63\u5ea6" in recent or "\u5b63\u5ea6\u62a5\u544a" in recent
            or not re.search(r"\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e|\u4e3b\u8981\u8d22\u52a1\u6570\u636e|\u4e3b\u8981\u8d22\u52a1\u6307\u6807", recent)):
        return
    if not re.search(fr"{year}\u5e74(?:\u5ea6)?{previous}\u5e74", recent):
        return
    return "summary", amount(values[0])


def parse(pages, code, period, *, first_pass=False):
    if not pages:
        return dict(identity={}, cells=[], quarters=[], rows=0)
    require(period.endswith("1231"), "Expected an annual publication")
    who = identify(pages, code, period)
    cells, quarters = [], []
    candidates = 0
    for pg, page in enumerate(pages, 1):
        if not PROFIT.search(norm(page)):
            continue
        lines = page.splitlines()
        for i, original in enumerate(lines):
            if "." not in original and "\uff0e" not in original:
                continue
            label = norm(original)
            window = norm("".join(lines[max(0, i - 4):i + 5]))
            if NEGATIVE.search(label) or not PROFIT.search(window) or not parent(lines, i):
                continue
            values = signed(original)
            if len(values) < 2:
                continue
            candidates += 1
            statement, recent = headers(pages, pg, i + 1)
            evidence = annual(statement, recent, original, values, period, pg, first_pass=first_pass)
            if evidence:
                cells.append([pg, i + 1, *evidence])
            if pg <= 24 and ("\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c" in window or "\u6bcd\u516c\u53f8\u6240\u6709\u8005" in window):
                # A quarterly heading may continue on the next page. Limit the lookback to the local title.
                prior = pages[pg - 2].splitlines()[-10:] if pg > 1 else []
                head = norm("".join((prior + lines[:i])[-18:]))
                if "\u5206\u5b63\u5ea6" in head:
                    head = head[max(0, head.rfind("\u5206\u5b63\u5ea6") - 12):]
                parts = four(head, original, values)
                if parts:
                    quarters.append([pg, i + 1, *parts])
    return dict(identity=who, cells=cells, quarters=quarters, rows=candidates)


def common(views, field, valid):
    sources = [{tuple(r[:1] + r[2:]) for r in view[field]} for view in views]
    matches = sorted(sources[0] & sources[1]) if valid else []
    different = {tuple(r[2:] if field == "cells" else r[1:]) for r in sources[0] | sources[1]}
    return [list(c) for c in matches], len(different) > 1


def document(data, code, period, proof, *, first_pass=False):
    a, b = [parse(data["pages"][k], code, period, first_pass=first_pass) for k in ("pdfium", "pypdf")]
    status, name = company(a["identity"], b["identity"])
    valid = len(data["pages"]["pdfium"]) == len(data["pages"]["pypdf"]) > 0 and not any(data["issues"].values())
    cells, disagreement = common((a, b), "cells", valid)
    quarters, competing = common((a, b), "quarters", valid)
    totals = {r[-1] for r in quarters}
    amounts_found = {r[-1] for r in cells}
    compared = bool(cells and quarters and not competing and not disagreement)
    return dict(code=code, period=period, source=data["source"], proof=proof,
                status=status, name=name, pages=len(data["pages"]["pdfium"]), errors=data["issues"],
                complete=valid, pdfium=a, pypdf=b, common=cells, quarters=quarters, conflict=[disagreement],
                competing=competing, checked_sum=compared, balanced=compared and totals == amounts_found)


def count(records):
    s = Counter()
    for r in records.values():
        s["reports"] += 1
        s["pages"] += r["pages"]
        for f in ("complete", "common", "quarters", "checked_sum", "balanced", "competing"):
            s[f] += int(bool(r[f]))
        s["annual_conflict"] += int(any(r["conflict"]))
        s["summary_and_statement"] += int(len({c[1] for c in r["common"]}) == 2)
        for reader in ("pdfium", "pypdf"):
            s[reader] += int(bool(r[reader]["cells"]))
            s[reader + "_quarters"] += int(bool(r[reader]["quarters"]))
    return dict(counts=s, identity=Counter(r["status"] for r in records.values()), proof=pin(records))
