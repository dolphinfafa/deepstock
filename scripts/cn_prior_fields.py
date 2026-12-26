"""Read the signed parent row before consulting any provider value. Return field digests and positions only."""
from __future__ import annotations

from collections import Counter
import re
import unicodedata

from scripts.cn_contemporary_covers import identify
from scripts.report_cn_correction_evidence import MONEY, amount, pin
from scripts.report_cn_interim_comparisons import CNY, NEGATIVE, SUBJECT, attested_layout, norm, parent
from scripts.report_cn_layout_review import DIRECT, identity

PROFIT = re.compile(r"\u5f52\u5c5e|\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c|\u6bcd\u516c\u53f8\u6240\u6709|\u51c0\u5229\u6da6|\u80a1\u4e1c\u7684\u51c0\u5229")
REJECT = re.compile(r"\u4e07\u5143|\u767e\u4e07\u5143|\u5343\u5143|\u7f8e\u5143|\u6e2f\u5143|\u97e9\u5143|\u65e5\u5143|\u6b27\u5143|\u5408\u5e76\u4e4b\u524d|\u975e\u7ecf\u5e38\u6027\u635f\u76ca\u9879\u76ee|\u5206\u5b63|\u5206\u90e8|\u9884\u6d4b|\u5907\u8003|\u6a21\u62df")
ADJUST = re.compile(r"\u8c03\u6574\u524d|\u8c03\u6574\u540e|\u66f4\u6b63\u524d|\u66f4\u6b63\u540e|\u91cd\u8ff0\u524d|\u91cd\u8ff0\u540e")
TRANS = str.maketrans({"\u2212": "-", "\ufe63": "-", "\uff08": "(", "\uff09": ")", "\uff05": "%", "\uff0c": ","})


def amounts(line):
    """Keep whole cents and signs. Withhold parentheses, detached signs and partial numbers."""
    clean = unicodedata.normalize("NFKC", line).translate(TRANS)
    if len(clean) > 1024:
        return []
    matches = list(MONEY.finditer(clean))
    if not matches:
        return []
    out = []
    for hit in matches:
        left, right = clean[:hit.start()], clean[hit.end():]
        if re.search(r"[(+\-\u2014\u2013\uff0d] *$|[0-9][,.]\s*$", left) or re.match(r"\s*[)%\u2030]|^[,.][0-9]", right):
            return []
        if re.search(r"(?:[0-9]{1,3},)+\s*$", left):
            return []
        out.append(amount(int(hit[2].replace(",", "") + hit[3]) * (-1 if hit[1] else 1)))
    return out


def line_heading(lines, n):
    """Only the printed subheadings nearest the row may supply before and after order."""
    for line in reversed(lines[max(0, n - 16):n]):
        values = ADJUST.findall(line)
        if len(values) >= 2:
            if values[0][:-1] == values[1][:-1] and {w[-1] for w in values[:2]} == {"\u524d", "\u540e"}:
                return "before_first" if values[0][-1] == "\u524d" else "after_first"
            return "unresolved"
    return ""


def summation(lines, index, period, tokens, recent):
    """Match the cumulative field to a dated summary. A change rate is never an amount."""
    year, prior = period[:4], str(int(period[:4]) - 1)
    month = str(int(period[4:6]))
    q3 = month == "9"
    head = recent.replace("\u81f3", "-").replace("\u2014", "-").replace("~", "-")
    ytd = "\u5e74\u521d-\u62a5\u544a\u671f\u672b" in head or "\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b" in head or "\u5e74\u521d-\u62a5\u544a\u671f\u671f\u672b" in head
    now, then = year + "\u5e741-" + month + "\u6708", prior + "\u5e741-" + month + "\u6708"
    current = now in head or ytd or ("\u672c\u62a5\u544a\u671f" in head and not q3)
    # A percentage-change heading mentions the prior year without printing its amount.
    reference = r"(?:\u4e0a\u5e74\u521d-\u4e0a\u5e74\u62a5\u544a\u671f\u672b|\u4e0a\u5e74\u5e74\u521d-\u62a5\u544a\u671f\u672b)" if q3 else r"(?:\u4e0a\u5e74\u540c\u671f|\u4e0a\u5e74\u540c\u65f6\u671f)"
    old = then in head or bool(re.search("(?<![\u6bd4\u4e0e\u8f83\u548c])" + reference + "(?!\u589e\u51cf|\u589e\u957f|\u76f8\u6bd4|\u53d8\u52a8)", head))
    detail = norm(lines[index])
    if not current or not CNY.search(head + detail) or REJECT.search(recent[-220:] + detail):
        return
    order = line_heading(lines, index)
    if old and len(tokens) == 3 and order in ("before_first", "after_first"):
        before, after = (1, 2) if order == "before_first" else (2, 1)
        return "explicit_" + order, tokens[0], tokens[after], tokens[before]
    if order or any(s in head for s in ("\u539f\u540c\u671f\u6570", "\u91cd\u8ff0\u524d", "\u8c03\u6574\u524d")):
        return
    if len(tokens) == 2 and not old and month in ("3", "9"):
        separate = re.search(r"(?:\u672c)?\u62a5\u544a\u671f\u5e74\u521d(?:-|\u5230)\u62a5\u544a\u671f\u671f?\u672b", head)
        if (separate or (q3 and ytd and "\u672c\u62a5\u544a\u671f" in head and "%" in detail)
                or (year + "\u5e747-9\u6708" in head and now in head)):
            return "cumulative_only", tokens[1], None, None
    if not old or len(tokens) != 2:
        return
    if q3 and "7-9\u6708" in head:
        return
    if not q3 and ("\u672c\u62a5\u544a\u671f\u672b" in head[-50:] and "\u4e0a\u5e74\u5ea6\u672b" in head[-50:]):
        return
    return "summary_pair", tokens[0], tokens[1], None


def candidate(pages, pg, lines, index, tokens, period):
    label = parent(lines, index)
    if not label:
        return
    head = lines[:index]
    statement_rows = [ln for page in pages[max(0, pg - 3):pg - 1] for ln in page.splitlines()] + head
    earlier = norm("".join(statement_rows[-185:]))
    last = earlier.rfind("\u5229\u6da6\u8868")
    recent = norm("".join(head[-24:]))
    text = norm(lines[index])
    if last >= 0:
        statement = earlier[max(0, last - 13):]
        position = attested_layout(statement, period)
        if (position and not re.search(r"\u73b0\u91d1\u6d41\u91cf\u8868|\u8d44\u4ea7\u8d1f\u503a\u8868|\u80a1\u4e1c\u6743\u76ca\u53d8\u52a8\u8868|\u6240\u6709\u8005\u6743\u76ca\u53d8\u52a8\u8868", statement)
                and not REJECT.search(statement[:180]) and len(tokens) == position[2]):
            a, b, _ = position
            return "statement_pair", tokens[a], tokens[b], None
    if pg > 18 or NEGATIVE.search(text):
        return
    context = norm("".join(lines[max(0, index - 2):index + 3]))
    if "\u4e0a\u5e02\u516c\u53f8" not in context or "\u80a1\u4e1c" not in context:
        return
    return summation(lines, index, period, tokens, recent)


def parse(pages, code, period):
    if not pages:
        return dict(identity={}, cells=[], rows=0)
    who = identify(pages, code, period)
    who["printed"] = identity(pages, code)
    cells = []
    total = 0
    for pg, page in enumerate(pages, 1):
        if not PROFIT.search(norm(page)):
            continue
        lines = [line for line in page.splitlines() if line.strip()]
        for i, line in enumerate(lines):
            if not MONEY.search(unicodedata.normalize("NFKC", line).translate(TRANS)):
                continue
            if not PROFIT.search(norm("".join(lines[max(0, i - 3):i + 4]))):
                continue
            tokens = amounts(line)
            if not 2 <= len(tokens) <= 4:
                continue
            info = candidate(pages, pg, lines, i, tokens, period)
            total += 1
            if info:
                cells.append([pg, i + 1, *info])
    return dict(identity=who, cells=cells, rows=total)


def company(left, right):
    if not left or not right:
        return "unreadable", None
    names = {r["legal"] for r in (left, right) if r["legal"]}
    identifiers = {r["printed"] for r in (left, right)}
    if len(names) > 1 or "other_code" in identifiers:
        return "conflict", None
    if any(r["original"] in ("other", "multiple") for r in (left, right)):
        return "conflict", None
    if any(r["corrected"] != "exact" for r in (left, right)):
        return "uncertain_period", None
    name = left["legal"] if left["legal"] and left["legal"] == right["legal"] else None
    if not name:
        return "uncertain_name", None
    return ("direct" if identifiers <= DIRECT else "name_only"), name


def document(data, code, period, proof):
    a, b = [parse(data["pages"][k], code, period) for k in ("pdfium", "pypdf")]
    status, name = company(a["identity"], b["identity"])
    same = len(data["pages"]["pdfium"]) == len(data["pages"]["pypdf"]) > 0
    clean = same and not any(data["issues"].values())
    groups = [{tuple(cell[:1] + cell[2:]) for cell in r["cells"]} for r in (a, b)]
    common = groups[0] & groups[1] if clean else set()
    candidates = groups[0] | groups[1]
    conflict = [len({z[i] for z in candidates if z[i]}) > 1 for i in (2, 3, 4)]
    return dict(code=code, period=period, source=data["source"], proof=proof,
                status=status, name=name, pages=len(data["pages"]["pdfium"]), errors=data["issues"],
                complete=clean, pdfium=a, pypdf=b, common=[list(r) for r in sorted(common)], conflict=conflict)


def count(records):
    totals = Counter()
    for rec in records.values():
        totals["papers"] += 1
        totals["complete"] += int(rec["complete"])
        totals["common"] += int(bool(rec["common"]))
        totals["pdfium"] += int(bool(rec["pdfium"]["cells"]))
        totals["pypdf"] += int(bool(rec["pypdf"]["cells"]))
        totals["current_dispute"] += int(rec["conflict"][0])
        totals["comparative_dispute"] += int(rec["conflict"][1])
        totals["before_dispute"] += int(rec["conflict"][2])
        totals["two_amounts"] += int(any(c[3] for c in rec["common"]))
        totals["three_amounts"] += int(any(c[4] for c in rec["common"]))
    return dict(summary=totals, statuses=Counter(c["status"] for c in records.values()), reports=pin(records))
