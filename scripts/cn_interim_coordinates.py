"""Identify dated interim columns from printed labels and cells on the same physical table."""
from __future__ import annotations

import re

from scripts.cn_issuer_coordinates import PARENT, SHARE, Word, money_cell
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_statement_evidence import require

PARENTS = (PARENT, "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6")
FULL = (SHARE, *PARENTS)
SPECIAL = re.compile(r"\u975e\u7ecf\u5e38|\u6263\u9664|\u7efc\u5408\u6536\u76ca|\u5c11\u6570\u80a1\u4e1c|\u6bcf\u80a1|\u6bcd\u516c\u53f8(?:\u672c\u62a5\u544a\u671f|\u5e74\u521d[\u5230\u81f3]\u62a5\u544a\u671f\u672b)?\u5229\u6da6\u8868|\u5907\u8003|\u6a21\u62df|\u9884\u6d4b")
DENOM = {"\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01\u5ba1\u8ba1\u7c7b\u578b:\u672a\u7ecf\u5ba1\u8ba1", "(\u9664\u7279\u522b\u6ce8\u660e\u5916,\u91d1\u989d\u5355\u4f4d\u5747\u4e3a\u4eba\u6c11\u5e01\u5143)", "\u91d1\u989d\u5355\u4f4d:\u5143", "\u5355\u4f4d:\u5143", "\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143", "\u5355\u4f4d:(\u4eba\u6c11\u5e01)\u5143", "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01", "\u5355\u4f4d:\u5143\u4eba\u6c11\u5e01"}
DENY = re.compile("\u4e07\u5143|\u5343\u5143|\u767e\u4e07\u5143|\u4ebf\u5143|\u5355\u4f4d:.{0,9}(?:\u7f8e\u5143|\u6e2f\u5143|\u6b27\u5143)")
YTD = re.compile(r"\u5e74\u521d[\u81f3\u5230]\u62a5\u544a\u671f(?:\u671f)?\u672b(?:\u91d1\u989d|\u53d1\u751f\u989d)?$")
QUARTER = re.compile("\u672c\u62a5\u544a\u671f\u5229\u6da6\u8868|7[-~\u81f3\u5230]9\u6708|\u672c\u5b63\u5ea6\u5229\u6da6\u8868")
STATEMENT = re.compile(r"^(?:[0-9\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d.\u3001()]+)?(\u5408\u5e76)?((?:\u5e74\u521d[\u5230\u81f3]\u62a5\u544a\u671f\u671f?\u672b|\u672c\u62a5\u544a\u671f|\u672c\u5b63\u5ea6)?)\u5229\u6da6\u8868$")
DASH = str.maketrans({"\u2014": "-", "\u2013": "-", "\u4e00": "-"})
LEADING = re.compile(r"^(?:[12][.\u3001]|[(][\u4e00\u4e8c12][)])")
CURRENT = re.compile(r"\u672c(?:\u671f|\u5e74|\u62a5\u544a\u671f)(?:\u53d1\u751f\u989d|\u91d1\u989d)?$")
COMPARATIVE = re.compile(r"\u4e0a(?:\u671f|\u5e74\u540c\u671f|\u5e74\u5ea6\u540c\u671f|\u5e74\u540c\u671f\u7d2f\u8ba1|\u5e74)(?:\u53d1\u751f\u989d|\u91d1\u989d)?(?:[(]\u8c03\u6574[\u524d\u540e][)])?$")


def mid(w):
    return (w.x + w.right) / 2


def compact(words):
    """Group separate text runs on a common baseline, preserving actual number and column boundaries."""
    rows = []
    for w in sorted(words, key=lambda z: (z.y, z.x)):
        if not rows or w.y - rows[-1][0].y > 3.6:
            rows.append([w])
        else:
            rows[-1].append(w)
    return [sorted(line, key=lambda w: w.x) for line in rows]


def combine(bunch):
    return Word(min(w.x for w in bunch), min(w.y for w in bunch), max(w.right for w in bunch),
                max(w.bottom for w in bunch), "".join(w.value for w in bunch))


def labels(words):
    """Allow indented first lines. Never include a second label, a number or a deduction."""
    for w in words:
        start = LEADING.sub("", w.value)
        if w.x > 180 or not start.startswith("\u5f52\u5c5e"):
            continue
        partial = start
        group = [w]
        for _ in range(5):
            if any(partial.startswith(raw) for raw in FULL):
                break
            if not any(raw.startswith(partial) for raw in FULL):
                break
            other = [t for t in words if w.x - 32 < t.x < w.x + 38 and 7 <= t.y - group[-1].y <= 22]
            if len(other) != 1:
                break
            partial += other[0].value
            group.append(other[0])
        base = next((key for key in FULL if partial.startswith(key)), "")
        if not base:
            continue
        tail = partial[len(base):]
        if tail not in ("", "(\u5143)"):
            # A partial parenthesis must be the complete loss convention on this row.
            loss = "(\u51c0\u4e8f\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)"
            for _ in range(2):
                if tail == loss or not loss.startswith(tail):
                    break
                lines = [v for v in words if w.x - 32 < v.x < w.x + 40 and 7 <= v.y - group[-1].y <= 21
                         and loss.startswith(tail + v.value)]
                if len(lines) != 1:
                    break
                tail += lines[0].value
                group.append(lines[0])
            if tail != loss or base == SHARE:
                continue
        if not tail:
            suffix = [v for v in words if w.x - 32 < v.x < w.x + 40 and 7 <= v.y - group[-1].y <= 21]
            if len(suffix) == 1 and suffix[0].value == "(\u5143)":
                group += suffix
                tail = "(\u5143)"
        if not SPECIAL.search(partial):
            yield ("summary" if base == SHARE else "consolidated"), group, tail == "(\u5143)"


def headings(words, end):
    """Only a complete year and month interval may stand for an explicit duration."""
    found = []
    pattern = re.compile(r"(?:(20[01]\d|2020)\u5e74)?(1|7)[-~\u81f3\u5230]([369])\u6708\u4efd?")
    for line in compact(words):
        for i, start in enumerate(line):
            if start.x < 140 or not re.match("^(?:20[0-9]|[17][-~\u81f3\u5230]|\u62a5\u544a\u671f)", start.value.translate(DASH)):
                continue
            seq = [start]
            for w in line[i + 1:i + 5]:
                if not -1 < w.x - seq[-1].right < 6:
                    break
                seq.append(w)
            for length in range(len(seq), 0, -1):
                current = combine(seq[:length])
                text = current.value.translate(DASH)
                if text.startswith("\u62a5\u544a\u671f(") and text.endswith(")"):
                    text = text[4:-1]
                hit = pattern.fullmatch(text)
                if hit and hit[3] == str(int(end[4:6])):
                    found.append((hit[1], hit[2], current))
                    break
    return [(y, m, w) for y, m, w in found if not any(
        other.x < w.x and other.right >= w.right and abs(w.y - other.y) < 4 for _, _, other in found)]


def summary_units(earlier, inline, y):
    recent = [w for w in earlier if w.y > y - 160]
    if any(DENY.search(w.value) or re.search("\u6a21\u62df|\u5907\u8003|\u5047\u8bbe|\u9884\u8ba1|\u9884\u6d4b|\u5206\u5b63\u5ea6|\u5206\u90e8\u4fe1\u606f", w.value) for w in recent):
        return False
    if inline:
        return True
    limits = [w.y for w in earlier if "\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e" in w.value and w.x < 206 and y - w.y <= 400]
    since = max(limits[-1] - 5, y - 400) if limits else y - 160
    scope = [w for w in earlier if w.y > since]
    return any(w.value in DENOM for w in scope) and not any(
        DENY.search(w.value) or "\u975e\u7ecf\u5e38\u6027\u635f\u76ca\u9879\u76ee" in w.value for w in scope)


def stack_ytd(words):
    parts = []
    for start in words:
        if not start.value.startswith("\u5e74\u521d") or YTD.fullmatch(start.value):
            continue
        followers = [w for w in words if abs(mid(w) - mid(start)) < 12 and 7 <= w.y - start.y <= 21]
        if len(followers) == 1 and YTD.fullmatch(start.value + followers[0].value):
            parts.append(combine([start, followers[0]]))
    return parts


def subcolumns(words):
    """Merge adjacent isolated characters in each subheading, never a numeric fragment."""
    out = []
    for line in compact(words):
        for i, w in enumerate(line):
            if w.value in ("\u5408\u5e76", "\u5408\u5e76\u6570", "\u6bcd\u516c\u53f8", "\u6bcd\u516c\u53f8\u6570"):
                out.append(w)
            elif w.value in ("\u5408", "\u6bcd"):
                group = line[i:i + (2 if w.value == "\u5408" else 3)]
                label = combine(group)
                if label.value in ("\u5408\u5e76", "\u6bcd\u516c\u53f8") and label.right - label.x <= 65:
                    out.append(label)
    return out


def summary_header(before, period):
    year = period[:4]
    prior_year = str(int(year) - 1)
    q3 = period.endswith("0930")

    # A preceding cash-flow table can carry a YTD heading with different column positions.
    ends = [w.y for w in before if w.x < 205 and ("\u73b0\u91d1\u6d41\u91cf\u51c0\u989d" in w.value or "\u6d3b\u52a8\u4ea7\u751f\u7684\u73b0\u91d1" in w.value)]
    if ends:
        before = [w for w in before if w.y > max(ends) + 4]
    before = before + stack_ytd(before)
    pairs = []
    for line in compact(before):
        for i, w in enumerate(line):
            if not w.value.startswith(("(1-", "(7-", "\u672c\u62a5\u544a\u671f(1-", "\u62a5\u544a\u671f(7-")):
                continue
            piece = combine(line[i:i + 2]) if not w.value.endswith("\u6708)") and i + 1 < len(line) and line[i + 1].value == "\u6708)" else w
            hit = re.fullmatch("(?:\u672c?\u62a5\u544a\u671f)?[(]([17])-([369])\u6708[)]", piece.value)
            if hit and hit[2] == str(int(period[4:6])):
                pairs.append((hit[1], piece))
    if len(pairs) == 2:
        first, second = sorted(pairs, key=lambda p: p[1].x)
        permitted = ("7", "1") if q3 else ("1", "1")
        if (first[0], second[0]) == permitted and any(
                w.value.startswith("\u5e74\u521d") and abs(mid(w) - mid(second[1])) < 14
                and 0 < second[1].y - w.y < 34 for w in before):
            return [("explicit_duration", second[1], [first[1]])]
    dated = headings(before, period)
    choices = []
    for y, m, cell in dated:
        if y not in (year, None) or m != "1":
            continue
        previous = [w for old, start, w in dated if old == prior_year and start == "1" and mid(w) > mid(cell)]
        quarter = [w for early, start, w in dated if early == year and start == "7" and mid(w) < mid(cell)]
        simple = [w for w in before if COMPARATIVE.fullmatch(w.value) and mid(w) > mid(cell)]
        if (y == year and (previous or (q3 and quarter))) or (not y and simple and cell.value.startswith("\u62a5\u544a\u671f(")):
            choices.append(("dated", cell, previous or quarter or simple))
    for w in before:
        if w.x < 140:
            continue
        if YTD.fullmatch(w.value):
            controls = [t for t in before if abs(t.y - w.y) < 23 and
                        (t.value.startswith(("\u4e0a\u5e74\u521d", "\u4e0a\u5e74\u5e74\u521d")) or t.value in ("\u672c\u62a5\u544a\u671f", "\u62a5\u544a\u671f") and t.x < w.x
                         or t.value.startswith("\u6bd4\u4e0a\u5e74\u540c\u671f") and t.x > w.x)]
            if controls:
                choices.append(("cumulative", w, controls))
        if not q3 and w.value == "\u672c\u62a5\u544a\u671f":
            prior = [v for v in before if v.x > w.right and abs(v.y - w.y) < 22 and COMPARATIVE.fullmatch(v.value)]
            if prior:
                choices.append(("current", w, prior))
    return choices


def single_header(choices):
    valid = []
    for key, entry, nearby in choices:
        available = [w for w in nearby if 37 <= abs(mid(w) - mid(entry)) <= 245 and abs(w.y - entry.y) <= 28]
        if available:
            nearest = min(available, key=lambda w: abs(mid(w) - mid(entry)))
            valid.append((key, entry, nearest))
    if len(valid) == 1:
        return valid[0]


def income_heading(before):
    """Keep the last income statement, including a plain title printed as three separate glyphs."""
    candidates = [(i, v) for i, v in enumerate(before) if v.value.endswith("\u5229\u6da6\u8868")]
    for i, w in enumerate(before):
        if w.value != "\u5229" or not 180 < w.x < 330:
            continue
        row = [v for v in before[i:i + 3] if abs(v.y - w.y) < 3]
        if len(row) == 3 and "".join(v.value for v in row) == "\u5229\u6da6\u8868":
            candidates.append((i + 2, combine(row)))
    if candidates:
        return max(candidates, key=lambda pair: pair[0])


def reporting_entity(table):
    """Entity headings above pairs of current and comparative columns."""
    entities = subcolumns(table)
    for a in entities:
        if a.value not in {"\u5408\u5e76", "\u5408\u5e76\u6570"}:
            continue
        parent = [w for w in entities if w.value in ("\u6bcd\u516c\u53f8", "\u6bcd\u516c\u53f8\u6570")
                  and abs(w.y - a.y) <= 4 and w.x > a.right]
        if len(parent) != 1:
            continue
        cells = sorted([w for w in table if 7 < w.y - a.y < 28 and w.x > 152 and
                        re.fullmatch("(?:\u672c\u671f|\u672c\u62a5\u544a\u671f|\u4e0a\u671f|\u4e0a\u5e74\u540c\u671f)(?:\u6570|\u91d1\u989d|\u53d1\u751f\u989d)?", w.value)], key=mid)
        if len(cells) != 4 or [w.value.startswith("\u672c") for w in cells] != [True, False, True, False]:
            continue
        if (mid(cells[0]) < mid(a) < mid(cells[1]) < mid(cells[2]) < mid(parent[0]) < mid(cells[3])
                and len({w.value for w in cells}) == 2 and mid(cells[1]) - mid(cells[0]) > 49):
            return "entity", cells[0], cells[1]


def next_page_label(page, following, period):
    """Only the ending of a split parent term may precede the minority row on the next page."""
    if not following:
        return
    left = [w for w in page if w.x < 155 and w.y > 659]
    top = [w for w in following if w.x < 155 and 51 < w.y < 142]
    if not left or len(top) < 2 or top[1].value != "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca":
        return
    a, b = left[-1], top[0]
    if (LEADING.sub("", a.value) + b.value not in PARENTS or not a.value.startswith("\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8")
            or abs(a.x - b.x) > 26 or top[1].y - b.y > 24):
        return
    if any(w.x > b.right + 3 and abs(w.y - b.y) < 8 for w in following):
        return
    caption = {"0331": "\u7b2c\u4e00\u5b63\u5ea6", "0630": "\u534a\u5e74\u5ea6", "0930": "\u7b2c\u4e09\u5b63\u5ea6"}[period[-4:]]
    if not any(caption in w.value and "\u62a5\u544a" in w.value for w in following if w.y < b.y):
        return
    return a, b


def stated_months(table, period):
    """Pair the stated year with the cumulative period in multi-period earnings grids."""
    proceeds = [i for i, w in enumerate(table) if "\u8425\u4e1a\u603b\u6536\u5165" in w.value or w.value.endswith("\u8425\u4e1a\u6536\u5165")]
    if not proceeds:
        return
    start = proceeds[0]
    units = [i for i, w in enumerate(table[:start]) if w.value in DENOM]
    if not units:
        return
    heading = table[units[-1]+1:start]
    years = {period[:4], str(int(period[:4]) - 1)}
    content = sorted([w for w in heading if w.x > 155 and w.value in years], key=mid)
    q1, q3 = period.endswith("0331"), period.endswith("0930")
    count = 4 if q3 else 2
    expected = [period[:4], str(int(period[:4]) - 1)] * (count // 2)
    if [w.value for w in content] == expected and max(v.y for v in content) - min(v.y for v in content) <= 4:
        terms = []
        for y in content:
            tail = [w for w in heading if abs(y.y - w.y) < 4 and -1 <= w.x - y.right <= 6]
            if len(tail) != 1:
                return
            terms.append((tail[0].value, combine([y, tail[0]])))
        if q1 and all(t in ("\u5e74\u7b2c\u4e00\u5b63\u5ea6", "\u5e74\u4e00\u5b63\u5ea6") for t, _ in terms):
            return "first_quarter", terms[0][1], terms[1][1]
        if period.endswith("0630") and all(t == "\u5e74\u534a\u5e74\u5ea6" for t, _ in terms):
            return "half_year", terms[0][1], terms[1][1]
        if not q3 or not all(re.fullmatch(r"\u5e74\u7b2c\u4e09\u5b63\u5ea6?(?:\(7-9)?", t) for t, _ in terms[:2]):
            return
        if not all(re.fullmatch(r"\u5e74\u524d\u4e09\u5b63\u5ea6?(?:\(1-9)?", t) for t, _ in terms[2:]):
            return
        labels = [w for t, w in terms]
    elif q3 and not content:
        quarterly = [w for w in heading if w.value in ("\u672c\u671f\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d")]
        years = [w for w in heading if w.value.startswith(("\u5e74\u521d\u81f3\u62a5\u544a", "\u4e0a\u5e74\u5e74\u521d\u81f3\u62a5"))]
        if len(quarterly) != 2 or len(years) != 2:
            return
        labels = sorted(quarterly + years, key=mid)
        if [w.value for w in labels[:2]] != ["\u672c\u671f\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d"]:
            return
        if not labels[2].value.startswith("\u5e74\u521d") or not labels[3].value.startswith("\u4e0a\u5e74"):
            return
    else:
        return
    intervals = sorted([w for w in heading if re.search(r"\([17]-9", w.value.translate(DASH))], key=mid)
    if len(intervals) != 4 or [re.search(r"\(([17])-9", w.value.translate(DASH))[1] for w in intervals] != list("7711"):
        return
    for col, times in zip(labels, intervals, strict=True):
        if not (-1 <= times.y - col.y <= 40 and abs(mid(times) - mid(col)) < 32):
            return
        if not any(w.value == "\u6708)" and abs(mid(col) - mid(w)) <= 34 and 3 < w.y - col.y < 49 for w in heading):
            return
    return "four_periods", labels[2], labels[3]


def consolidated_header(before, period):
    """Use the closest complete income table and its actual subcolumn when the page is shared."""
    latest = income_heading(before)
    if not latest:
        return
    pos, title = latest
    info = STATEMENT.fullmatch(title.value)
    if not info:
        return
    table = before[pos + 1:]
    if not any(v.value in DENOM for v in table) or any(DENY.search(w.value) for w in table):
        return
    if any(k in w.value for w in table for k in ("\u6bcd\u516c\u53f8\u8d44\u4ea7\u8d1f\u503a\u8868", "\u73b0\u91d1\u6d41\u91cf\u8868", "\u9884\u8ba1", "\u9884\u6d4b", "\u6a21\u62df", "\u5047\u8bbe", "\u5907\u8003", "\u5206\u90e8\u4fe1\u606f")):
        return
    if not any("\u8425\u4e1a" in w.value and ("\u6536\u5165" in w.value or "\u5229\u6da6" in w.value) for w in table):
        return
    if period.endswith("0930") and info[2] in ("\u672c\u62a5\u544a\u671f", "\u672c\u5b63\u5ea6"):
        return
    if not period.endswith("0930") and any(re.search("7[-~\u81f3\u5230]9\u6708|\u5e74\u7b2c\u4e09\u5b63\u5ea6", w.value.translate(DASH)) for w in table):
        return
    if period.endswith("0630") and info[2] == "\u672c\u5b63\u5ea6":
        return
    if info[1]:
        directed = stated_months(table, period)
        if directed:
            return directed
    if period.endswith("0930"):
        if not info[2].startswith("\u5e74\u521d") or any(
                QUARTER.search(w.value.translate(DASH)) for w in table):
            return
    entity = reporting_entity(table)
    if entity:
        return entity
    marked = [w for w in table if w.x >= 155]
    matches = []
    for w in marked:
        if CURRENT.fullmatch(w.value):
            nearby = [s for s in marked if COMPARATIVE.fullmatch(s.value) and s.x > w.x]
            matches.append(("current", w, nearby))
    # Split grids may put the years and month spans above separate reporting entities.
    if not matches:
        dates = headings(marked, period)
        for y, start, cell in dates:
            if y == period[:4] and start == "1":
                dates_before = [v for yr, m, v in dates if yr == str(int(y) - 1) and m == "1"
                                and abs(v.y - cell.y) <= 4]
                if dates_before:
                    matches.append(("period", cell, dates_before))
    stamp = single_header(matches)
    if not stamp:
        return
    _, main, prior = stamp
    heads = subcolumns([v for v in table if 6 < v.y - main.y <= 38 and v.x >= 143])
    combined = [t for t in heads if t.value in {"\u5408\u5e76", "\u5408\u5e76\u6570"}]
    standalone = [t for t in heads if t.value in ("\u6bcd\u516c\u53f8", "\u6bcd\u516c\u53f8\u6570")]
    if not combined and not standalone:
        return ("consolidated", main, prior) if info[1] else None
    if len(combined) != 2 or len(standalone) != 2:
        return
    a, b = sorted(combined, key=mid)
    c, d = sorted(standalone, key=mid)
    if mid(a) < mid(main) < mid(c) < mid(b) < mid(prior) < mid(d) and mid(c) - mid(a) >= 44:
        return "split", a, c


def column_value(page, group, header):
    """Read a cell relative to the printed heading and the closest known neighbor."""
    _, head, other = header
    distance = abs(mid(head) - mid(other))
    if header[0] in ("dated", "cumulative") and mid(head) > mid(other) and distance > 132:
        distance /= 2
    radius = min(87, distance / 2)
    x = mid(head)
    left = max(w.right for w in group)
    boundary = min((v.y for v in page if v.y > group[-1].y + 6 and v.x < left - 28 and v not in group),
                   default=2000)
    zone = [v for v in page if group[0].y - 5 <= v.y < min(boundary - 2, group[-1].y + 11)
            and v.x > left - 1]
    if not zone or head.x < left - 25:
        return
    anchors = [v for v in zone if abs(mid(v) - x) < radius and v.x >= x - radius - 6 and v.right <= x + radius + 6]
    if not anchors or not any(re.match("-?[0-9]", v.value) for v in zone if v not in anchors):
        return
    if any(z not in anchors and any(min(z.right, p.right) - max(z.x, p.x) > -2.5 and abs(z.y - p.y) < 8
                                    for p in anchors) for z in zone):
        return
    anchors.sort(key=lambda w: (w.y, w.x))
    # A detached sign, enclosing parenthesis or unit cannot be discarded.
    for w in page:
        if w in anchors or w in group:
            continue
        if -5 <= anchors[0].y - w.y < 14 and -1 < anchors[0].x - w.right < 24 and w.value in (
                "-", "+", "(", "\u2014", "\u2013", "\u2015", "\ufe63", "\u00af", "\u02c9"):
            return
        if abs(w.y - anchors[-1].y) < 8 and -1 < w.x - anchors[-1].right < 10 and w.value in (")", "%", "\u2030"):
            return
    signed = money_cell(anchors)
    if signed is not None:
        return signed, anchors


def page_cells(pages, n, period):
    require(re.fullmatch(r"20[0-9]{2}(?:0331|0630|0930)", period), "Interim date required")
    page = pages[n]
    results = []
    candidates = [(*item, None) for item in labels(page)]
    split = next_page_label(page, pages.get(n + 1), period)
    if split:
        candidates.append(("consolidated", [split[0]], False, split[1]))
    for kind, group, inline, continuation in candidates:
        y = group[0].y
        earlier = [w for w in page if w.y < y - 5.5]
        if kind == "summary":
            if n > 18:
                continue
            before = [w for w in earlier if w.y > y - 160]
            if not summary_units(earlier, inline, y):
                continue
            header = single_header(summary_header(before, period))
        else:
            before = [w for p in range(max(1, n - 2), n) for w in pages[p]] + earlier
            header = consolidated_header(before, period)
        if not header:
            continue
        value = column_value(page, group, header)
        if not value:
            continue
        signed, parts = value
        results.append(dict(page=n, role=kind, pattern=header[0],
                            label=[t.box() for t in group], column=[t.box() for t in header[1:]],
                            cell=[t.box() for t in parts], token=amount(signed),
                            continuation=continuation.box() if continuation else None))
    return results
