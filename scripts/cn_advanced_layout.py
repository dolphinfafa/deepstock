"""Independent signed YTD and consolidated row checks on native text. No provider input."""
from __future__ import annotations

from itertools import accumulate
import re
import unicodedata

from scripts.cn_prior_annual_fields import OTHER, OUTSIDE, narrative, signed
from scripts.cn_prior_fields import ADJUST, PROFIT, REJECT, TRANS
from scripts.report_cn_correction_evidence import MONEY, amount
from scripts.report_cn_interim_comparisons import CNY, NEGATIVE, headers, norm, parent
from scripts.report_cn_statement_evidence import require

PAIR = re.compile(
    r"(?<!\u4e0a)\u5e74\u521d(?:\u81f3|\u5230|-)\u62a5\u544a\u671f\u671f?\u672b(?:\(1-([39])\u6708\))?"
    r"\u4e0a\u5e74\u521d(?:\u81f3|\u5230|-)\u4e0a\u5e74\u62a5\u544a\u671f\u671f?\u672b(?:\(1-([39])\u6708\))?\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf\(%\)")
COLUMNS = re.compile(r"(?:\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d|\u672c\u671f\u53d1\u751f\u989d\u4e0a\u671f\u53d1\u751f\u989d)\u5408\u5e76\u6bcd\u516c\u53f8\u5408\u5e76\u6bcd\u516c\u53f8")
FIRST = re.compile(r"(?:\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d|\u672c\u671f\u53d1\u751f\u989d\u4e0a\u671f\u53d1\u751f\u989d|\u672c\u5e74\u91d1\u989d\u4e0a\u5e74\u91d1\u989d)")
RATIO = re.compile(r"(?:\u4e0d\u9002\u7528|[-]?(?:\d{1,3}(?:,\d{3})+|\d{1,9})(?:\.\d{1,4})?%?|--?)")
LABEL = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"


def clean(text):
    return unicodedata.normalize("NFKC", text).translate(TRANS)


def ytd_heading(text, period):
    if period[4:] not in {"0331", "0930"}:
        return False
    head = norm(text).replace("\u2014", "-").replace("~", "-")
    matches = list(PAIR.finditer(head))
    if not matches or not CNY.search(head) or REJECT.search(head[-240:]) or OTHER.search(head[-240:]):
        return False
    hit = matches[-1]
    tail = head[hit.end():]
    if hit[1] != hit[2] or (hit[1] and hit[1] != period[5]) or (period.endswith("0930") and hit[1] != "9"):
        return False
    return bool(tail.startswith(("\u8425\u4e1a\u6536\u5165", "\u8425\u4e1a\u603b\u6536\u5165")) and len(tail) <= 130
                and not re.search(r"\u672c\u62a5\u544a\u671f|\u51c0\u5229\u6da6|\u5e74\u521d|\u5e74\u672b|\u4e0a\u5e74|\u5b63\u5ea6|7-9\u6708|\u80a1\u4e1c|\u9879\u76ee|\u5355\u4f4d", tail)
                and not re.search(r"\u4ebf\u5143|\u4e07\u5143|\u5343\u5143|\u7f8e\u5143|\u6e2f\u5143", head[-350:])
                and not ADJUST.search(head[max(0, hit.start() - 85):]))


def pair_line(line):
    """Exactly two yuan amounts plus the non-monetary change column. A separated minus vetoes the row."""
    cleaned = clean(line).strip()
    hits = list(MONEY.finditer(cleaned))
    if len(hits) < 2:
        return
    first, second = hits[:2]
    if first.start() or not cleaned[first.end():second.start()].isspace():
        return
    tail = cleaned[second.end():]
    if not tail or not tail[0].isspace() or not RATIO.fullmatch(tail.strip()):
        return
    pair = signed(cleaned[:second.end()])
    if len(pair) == 2:
        return amount(pair[0]), amount(pair[1])


def summary_heading(text, label, period):
    head = norm(text).replace("\u2014", "-").replace("~", "-")
    if not (CNY.search(head[-350:]) or label == LABEL + "(\u5143)"):
        return
    year, end = int(period[:4]), period[4:]
    if end == "1231":
        match = re.search(fr"{year}\u5e74{year-1}\u5e74(?:\u672c\u671f\u6bd4\u4e0a\u5e74\u540c\u671f|\u672c\u5e74\u6bd4\u4e0a\u5e74)\u589e\u51cf(?:\(%\))?{year-2}\u5e74", head)
        kind = "annual_three"
    elif end == "0630":
        match = re.search(r"(?:\u672c)?\u62a5\u544a\u671f\(1-6\u6708\)\u4e0a\u5e74\u540c\u671f\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf\(%\)", head)
        kind = "first_half"
    elif end == "0930":
        match = re.search(fr"{year}\u5e747-9\u6708\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf\(%\){year}\u5e741-9\u6708\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf\(%\)", head)
        kind = "third_rates"
        if not match:
            match = re.search(r"(?:\u672c)?\u62a5\u544a\u671f\(7-9\u6708\)\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f?\u672b\(1-9\u6708\)\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf\(%\)", head)
            kind = "third_periods"
    else:
        return
    if not match:
        return
    tail = head[match.end():]
    near = head[max(0, match.start() - 65):]
    if (tail.startswith(("\u8425\u4e1a\u6536\u5165", "\u8425\u4e1a\u603b\u6536\u5165")) and len(tail) < 245
            and not re.search(r"\u672c\u62a5\u544a\u671f|\u51c0\u5229\u6da6|\u5e74\u521d|\u4e0a\u5e74|\u5b63\u5ea6|\u80a1\u4e1c|\u5355\u4f4d|\u91cd\u8ff0|\u539f\u540c\u671f|\u8d22\u52a1\u6307\u6807", tail)
            and not ADJUST.search(near) and not OTHER.search(near) and not REJECT.search(near)
            and not re.search(r"\u4ebf\u5143|\u4e07\u5143|\u7f8e\u5143|\u6e2f\u5143|\u5343\u5143|\u6b27\u5143", head[-350:])):
        return kind


def summary_line(text, kind):
    """Bind every field in order, even the non-selected comparison and percentage columns."""
    columns = text.split()
    mode = {"annual_three": "mmrm", "first_half": "mmr", "third_rates": "mrmr", "third_periods": "mmr"}[kind]
    if len(columns) != len(mode):
        return
    values = []
    for item, role in zip(columns, mode):
        if role == "m":
            if not MONEY.fullmatch(item):
                return
            values.append(amount(signed(item)[0]))
        elif not RATIO.fullmatch(item) or (kind == "third_rates" and not item.endswith("%")):
            return
    if kind.startswith("third"):
        return values[1], None
    return values[0], values[1]


def summaries(lines, period):
    for i, line in enumerate(lines):
        if not norm(line).startswith("\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8"):
            continue
        head = "".join(lines[max(0, i - 44):i])
        text = ""
        for j in range(i, min(i + 4, len(lines))):
            row = clean(lines[j])
            hit = MONEY.search(row)
            text += norm(row[:hit.start()] if hit else row)
            if hit:
                if text not in (LABEL, LABEL + "(\u5143)"):
                    break
                kind = "reported_ytd" if ytd_heading(head, period) else summary_heading(head, text, period)
                if kind:
                    body = row[hit.start():]
                    pair = pair_line(body) if kind == "reported_ytd" else summary_line(body, kind)
                    if pair:
                        yield [j + 1, kind, *pair]
                break
            if not (LABEL + "(\u5143)").startswith(text):
                break


def portion(value, actual):
    delta = abs(value - actual)
    if not delta:
        return "equal"
    if delta <= 2:
        return "through_two_fen"
    if delta <= 100:
        return "through_yuan"
    if delta * 100 <= abs(value):
        return "through_one_percent"
    return "larger"


def quarter_difference(data, original):
    if not original.get("checked_sum"):
        return None
    results = set()
    for engine in ("pdfium", "pypdf"):
        rows = original[engine]
        pages = data["pages"][engine]
        totals = set()
        sums = set()
        for pg, line, label, expected in rows["cells"]:
            values = signed(pages[pg - 1].splitlines()[line - 1])
            require(values and amount(values[0]) == expected, "Different annual column")
            totals.add(values[0])
        for pg, line, *tokens in rows["quarters"]:
            values = signed(pages[pg - 1].splitlines()[line - 1])
            require(len(values) == 4 and [amount(v) for v in (*values, *accumulate(values))] == tokens,
                    "Changed quarterly cells")
            sums.add(sum(values))
        require(len(totals) == len(sums) == 1, "Ambiguous annual or quarterly comparison")
        results.add((totals.pop(), sums.pop()))
    require(len(results) == 1, "Different signed readings")
    value, summed = results.pop()
    require((value == summed) == original["balanced"], "Different original comparison")
    return dict(distance=portion(value, summed), zero=(value == 0 or summed == 0), opposite=value * summed < 0)


YTC = re.compile(r"\u5e74\u521d(?:\u81f3|\u5230)\u62a5\u544a\u671f\u671f?\u672b|\u5e74\u521d\u5230\u62a5\u544a\u671f\u671f?\u672b|\u5e74\u521d\u81f3\u672c\u62a5\u544a\u671f\u672b")
CURRENCY = re.compile(r"(?:\u91d1\u989d)?\u5355\u4f4d(?:\u4e3a|:)?\(?\u4eba\u6c11\u5e01\u5143\)?|\u5e01\u79cd:?\u4eba\u6c11\u5e01\u5355\u4f4d:?\u5143")


def consolidated(statement, period, count):
    """Establish current-year and comparative direction from the consolidated table heading."""
    year = period[:4]
    end = period[4:]
    stop = re.search(r"(?:\u8425\u4e1a\u603b\u6536\u5165|\u8425\u4e1a\u6536\u5165|\u5229\u606f\u6536\u5165)", statement)
    if not stop or stop.start() > 250 or OUTSIDE.search(statement):
        return
    head = statement[:stop.start()].replace("\u2014", "-").replace("~", "-")
    if (not (CNY.search(head) or CURRENCY.search(head)) or OTHER.search(head) or REJECT.search(head)
            or "\u9879\u76ee" not in head or "\u5229\u6da6\u8868" not in head or ADJUST.search(head)):
        return
    title = head[head.index("\u5229\u6da6\u8868") + 3:]
    season = str(int(period[4:6]))
    span = year + r"\u5e741\u6708?(?:-|\u81f3|\u5230)" + season + r"\u6708\u4efd?"
    dated = re.search(span, title)
    if end == "1231":
        dated = dated or (year + "\u5e74\u5ea6" in title)
        if re.search(r"\u534a\u5e74\u5ea6|\u5b63\u5ea6|1\u6708?[-\u81f3\u5230][369]\u6708", title):
            return
    elif end == "0630":
        dated = dated or year + "\u5e74\u534a\u5e74\u5ea6" in title
    elif end == "0930":
        if re.search(r"7\u6708?[-\u81f3\u5230]9\u6708|\u672c\u62a5\u544a\u671f\u5229\u6da6\u8868", head):
            return
    elif end != "0331":
        return
    if not dated and not (end in ("0331", "0930") and YTC.search(head)):
        return
    paired = (re.search(span + str(int(year) - 1) + r"\u5e741\u6708?(?:-|\u81f3|\u5230)" + season + r"\u6708\u4efd?", title)
              or (end == "0630" and year + "\u5e74\u534a\u5e74\u5ea6" + str(int(year) - 1) + "\u5e74\u534a\u5e74\u5ea6" in title))
    if (count == 2 and "\u5408\u5e76\u5229\u6da6\u8868" in head and "\u6bcd\u516c\u53f8" not in title
            and (FIRST.search(title) or paired or "\u672c\u5e74\u6570\u4e0a\u5e74\u6570" in title)):
        return "dated_consolidated"
    if count == 4 and (COLUMNS.search(title)
                            or re.search(r"(?:\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d|\u672c\u671f\u53d1\u751f\u989d\u4e0a\u671f\u53d1\u751f\u989d)\u9879\u76ee\u5408\u5e76\u6bcd\u516c\u53f8\u5408\u5e76\u6bcd\u516c\u53f8", title)):
        return "dated_four"


def regular(pages, n, lines, i, period):
    row = lines[i]
    if not parent(lines, i) or NEGATIVE.search(norm(row)) or narrative(row):
        return
    values = signed(row)
    if len(values) not in (2, 4):
        return
    cleaned = MONEY.sub("", clean(row))
    if re.search(r"[0-9]{2}|[-+]\s*$|%|\d,|,\d|\.\d", cleaned):
        return
    statement, _ = headers(pages, n, i + 1)
    kind = consolidated(statement, period, len(values))
    if kind:
        return [n, i + 1, kind, amount(values[0]), amount(values[len(values) // 2])]


def scan(pages, period):
    found = []
    for n, page in enumerate(pages, 1):
        if not PROFIT.search(norm(page)):
            continue
        lines = page.splitlines()
        if n <= 14:
            found.extend([n, *entry] for entry in summaries(lines, period))
        if "\u5229\u6da6" not in norm(page) and "\u5f52\u5c5e\u4e8e" not in norm(page):
            continue
        for i, row in enumerate(lines):
            if not MONEY.search(clean(row)):
                continue
            if not PROFIT.search(norm("".join(lines[max(i - 4, 0):i + 5]))):
                continue
            entry = regular(pages, n, lines, i, period)
            if entry:
                found.append(entry)
    return found


def evidence(data, original):
    require(original["complete"] and data["source"] == original["source"]
            and all(not t for t in data["issues"].values())
            and all(len(v) == original["pages"] for v in data["pages"].values()), "Incomplete native evidence")
    period = original["period"]
    views = {k: scan(data["pages"][k], period) for k in ("pdfium", "pypdf")}
    left, right = [{(n, *terms) for n, line, *terms in rows} for rows in views.values()]
    common = [list(r) for r in sorted(left & right)]
    alternative = {r[2] for r in left | right}
    prior = {r[3] for r in left | right if r[3]}
    old = {r[3] for k in views for r in original[k]["cells"]}
    other = {r[4] for k in views for r in original[k]["cells"] if len(r) > 4 and r[4]}
    conflicting = len(alternative | old) > 1
    compared = len(other | prior) > 1
    return dict(source=data["source"], proof=original["proof"], period=period, code=original["code"],
                readers=views, common=common, control=bool(original["common"]), conflict=conflicting,
                prior_conflict=compared, quarter=quarter_difference(data, original))
