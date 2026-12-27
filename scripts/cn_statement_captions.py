"""Read literal periods in four-column captions and adjacent wrapped labels. No imputation or guessed time."""
from __future__ import annotations

import re

from scripts import cn_statement_units as units
from scripts.cn_comparative_flow import explicit, heading
from scripts.cn_comparative_scope import READERS, pin, require
from scripts.cn_unshared_income import DETACHED, LABELS, LOSS, bounds, make_lines


ELIGIBLE = ("period", "no_sales")
FIRST = re.compile(r"\u4e00\u3001(?:\u8425\u4e1a\u603b\u6536\u5165|\u8425\u4e1a\u6536\u5165)")
GROUP = re.compile(r"(?:\(\u4e8c\)|\u4e8c[.\u3001])\u6309\u6240\u6709\u6743\u5f52\u5c5e\u5206\u7c7b[:]?")
BUSINESS = re.compile(r"(?:\(\u4e00\)|\u4e00[.\u3001])\u6309\u7ecf\u8425\u6301\u7eed\u6027\u5206\u7c7b[:]?")
SPLIT = re.compile(r"(?:1[.\u3001])?\u6301\u7eed\u7ecf\u8425\u51c0\u5229\u6da6")
STOP = re.compile(r"(?:2[.\u3001])?\u7ec8\u6b62\u7ecf\u8425\u51c0\u5229\u6da6")


def separation(row, label):
    """A number embedded inside a single label run has no independent horizontal position."""
    offset = 0
    for x, part in row["runs"]:
        if offset < len(label) < offset + len(part):
            return None
        if offset == len(label):
            return x
        offset += len(part)


def income_start(rows):
    """An ordered, contiguous label may straddle a numeric line but cannot cross a page."""
    for i, row in enumerate(rows[:22]):
        if not row["text"].startswith("\u4e00\u3001"):
            continue
        label = ""
        amount, left = None, []
        for j in range(i, min(i+3, len(rows))):
            part = rows[j]
            if part["page"] != row["page"] or DETACHED.fullmatch(part["text"]):
                return None
            sides = units.suffix(part)
            if sides:
                if amount is not None:
                    return None
                added = sides[0]
                amount = separation(part, added)
                if amount is None and not (j == i and FIRST.fullmatch(added)):
                    return None
            else:
                added = part["text"]
                left.extend(x for x, _ in part["runs"])
            label += added
            if FIRST.fullmatch(label) and sides and j == i:
                return i, False, None
            if amount is not None and FIRST.fullmatch(label) and left and max(left) < amount:
                return i, True, max(left)
        return None


def across_pages(start, rows, period):
    """Strip only a consecutive pair of printed page markers and a matching running report title."""
    if not rows or not all(start <= v["page"] <= start + 1 for v in rows):
        return
    if rows[-1]["page"] == start:
        return rows
    turn = next(i for i, r in enumerate(rows) if r["page"] != start)
    if turn < 1:
        return
    foot, head = rows[turn-1], rows[turn]
    match = re.fullmatch(r"([1-9]\d{0,2})/([1-9]\d{0,2})", foot["text"])
    if (not match or int(match[1]) != start or start >= int(match[2]) or period[4:] != "0930"
            or head["text"] != period[:4] + "\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a"):
        return
    return rows[:turn-1] + rows[turn+1:]


def captions(rows, period):
    """Missing duration is allowed only with the two stated July and two stated January intervals."""
    times, marks, issuers = [], [], []
    at = 0
    for row in rows:
        line = row["text"]
        if line in units.duration(period):
            times.append(line)
        else:
            match = units.PREPARER.match(line)
            if match:
                issuers.append(match[1])
                line = line[match.end():]
            if line:
                unit = units.UNIT.fullmatch(line)
                if unit is None:
                    break
                marks.append([line, unit["first"] or unit["last"]])
        at += 1
    if len(times) > 1 or len(issuers) > 1 or len(marks) != 1 or units.SCALES[marks[0][1]] != 1:
        return "duration_or_currency"
    if not times and not period.endswith("0930"):
        return "unstated_period"
    choices = [(fields, spans) for fields in units.layouts(period) if (spans := bounds(rows[at:], fields))]
    if len(choices) != 1:
        return "columns"
    fields, spans = choices[0]
    width = 4 if period.endswith("0930") else 2
    if width == 4:
        intervals = ["(7-9\u6708)", "(7-9\u6708)", "(1-9\u6708)", "(1-9\u6708)"]
        require(all(v.endswith(t) for v, t in zip(fields[-4:], intervals, strict=True)), "Wrong quarter labels")
    return dict(width=width, scale=1, positions=spans[-width:], left=spans[-width-1][-1],
                issuer=pin(issuers[0]) if issuers else None, embedded=not times,
                evidence=pin([period, times, marks, issuers, fields]))


def view(points, period, engine):
    lines = make_lines(points, engine)
    starts = [i for i, r in enumerate(lines) if explicit(r["text"], engine)]
    if len(starts) != 1 or not units.TITLE.fullmatch(lines[starts[0]]["text"]):
        return "title"
    start, = starts
    stop = next((i for i in range(start + 1, len(lines)) if heading(lines[i]["text"])), len(lines))
    rows = lines[start+1:stop]
    hit = income_start(rows)
    if not hit:
        return "sales"
    i, wrapped, left = hit
    original = rows[:i]
    body = across_pages(lines[start]["page"], original, period)
    if body is None or not original or original[-1]["page"] != rows[i]["page"]:
        return "page"
    head = captions(body, period)
    if isinstance(head, str):
        return head
    if wrapped and left >= head["positions"][0][0]:
        return "sales_position"
    turned = len(body) != len(original)
    head.update(wrapped=wrapped, turned=turned, evidence=pin([head["evidence"], wrapped, turned]))
    return dict(head=head, title=lines[start]["page"], rows=rows[i:])


def assembled(rows, start):
    """Read the full label before and after its only amount row, keeping complete signed loss notes attached."""
    first = rows[start]
    label, line, ending = "", None, None
    for j in range(start, min(start+8, len(rows))):
        row = rows[j]
        if row["page"] != first["page"] or DETACHED.fullmatch(row["text"]):
            break
        parts = units.suffix(row)
        if parts:
            if line is not None:
                break
            label += parts[0]
            line, ending = row, j
        else:
            label += row["text"]
        if line is None or (j + 1 < len(rows) and (DETACHED.fullmatch(rows[j+1]["text"])
                           or rows[j+1]["text"].startswith(("(\u51c0\u4e8f", "(\u4e8f")))):
            continue
        value = LOSS.sub("", label)
        hits = [k for k, pattern in LABELS.items() if pattern.fullmatch(value)]
        if len(hits) == 1:
            return hits[0], dict(start=start, stop=j, at=ending, line=line, label=pin(label), rows=rows[start:j+1])


def ownership(rows, net, parent):
    """A longer gap must be explained completely by continuing and discontinued operations and a page turn."""
    middle = rows[net["stop"]+1:parent["start"]]
    if not middle:
        return True
    if len(middle) > 28:
        return False
    # Complete labels only. Do not infer a missing category from the length of the gap.
    labels = []
    for item in middle:
        v = item["text"]
        if re.fullmatch(r"\d{1,3}/\d{1,3}|20(?:1\d|20)\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", v):
            continue
        prefix = units.suffix(item)
        labels.append(prefix[0] if prefix else v)
    words = "".join(labels)
    if GROUP.fullmatch(words):
        return True
    disclaimer = r'(?:\((?:\u51c0)?\u4e8f\u635f\u4ee5[\u201c"][-\u2014\uff0d][\u201d"]\u53f7\u586b\u5217\))?'
    order = BUSINESS.pattern + SPLIT.pattern + disclaimer + STOP.pattern + disclaimer + GROUP.pattern
    return re.fullmatch(order, words) is not None


def positions(rows):
    found = {k: [] for k in LABELS}
    for i, row in enumerate(rows):
        if not row["text"].startswith(units.BEGIN) or i and DETACHED.fullmatch(rows[i-1]["text"]):
            continue
        hit = assembled(rows, i)
        if hit:
            found[hit[0]].append(hit[1])
    for k, matches in found.items():
        if len(matches) != 1:
            return ("multiple_" if matches else "no_") + k
    net, owner, minority = triples = [v[0] for v in found.values()]
    if not (net["stop"] < owner["start"] and owner["stop"] + 1 == minority["start"]
            and owner["line"]["page"] == minority["line"]["page"] and ownership(rows, net, owner)):
        return "order"
    return triples


def check(points, period, reason):
    require(reason in ELIGIBLE and period[4:] in ("0331", "0630", "0930", "1231")
            and tuple(READERS) == ("pdfium", "pypdf"), "Unknown original reading")
    tables = [view(points, period, engine) for engine in READERS]
    out = units.reconcile(points, tables, False, positions)
    if not isinstance(tables[0], str) and out["result"] != "reader_header":
        modes = [[v["head"]["embedded"], v["head"]["wrapped"], v["head"]["turned"]] for v in tables]
        if modes[0] != modes[1] or not any(modes[0]):
            return dict(result="no_new_position")
        out.update(embedded=modes[0][0], wrapped=modes[0][1], turned=modes[0][2])
    return out
