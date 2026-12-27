"""Independent physical reading of retained consolidated statements with explicit reported units."""
from __future__ import annotations

import re

from scripts import cn_unshared_income as original
from scripts.cn_comparative_flow import SALES, explicit, heading
from scripts.cn_comparative_scope import READERS, pin, require
from scripts.report_cn_correction_evidence import amount


SCALES = {"\u5143": 1, "\u5343\u5143": 1000, "\u4e07\u5143": 10000, "\u767e\u4e07\u5143": 1000000}
UNIT = re.compile(r"(?:(?:\u91d1\u989d)?\u5355\u4f4d:)?(?:\u4eba\u6c11\u5e01(?P<first>\u767e\u4e07\u5143|\u4e07\u5143|\u5343\u5143|\u5143)|(?P<last>\u767e\u4e07\u5143|\u4e07\u5143|\u5343\u5143|\u5143)\u5e01\u79cd:\u4eba\u6c11\u5e01)"
                  r"(?:\u5ba1\u8ba1\u7c7b\u578b:\u672a\u7ecf\u5ba1\u8ba1)?$")
PREPARER = re.compile(r"\u7f16\u5236\u5355\u4f4d:([^:()|]+?(?:\u6709\u9650\u8d23\u4efb\u516c\u53f8|\u80a1\u4efd\u6709\u9650\u516c\u53f8|\u6709\u9650\u516c\u53f8))")
TITLE = re.compile(r"(?:[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341\d]+[.\u3001])?\u5408\u5e76\u5229\u6da6\u8868")
SOURCE = ("period", "currency", "scaled")


def duration(period):
    year, month = period[:4], int(period[4:6])
    forms = {year + "\u5e741" + mark + str(month) + "\u6708" for mark in ("-", "\u2014", "\u2013", "\u81f3")}
    if month == 12:
        forms.add(year + "\u5e74\u5ea6")
    return forms


def layouts(period):
    yield from original.headers(period)
    year, month = int(period[:4]), int(period[4:6])
    if month == 9:
        return
    for note in ((), ("\u9644\u6ce8",), ("\u9644\u6ce8\u4e94",), ("\u9644\u6ce8\u516d",), ("\u9644\u6ce8\u4e03",)):
        if month == 12:
            yield ("\u9879\u76ee", *note, f"{year}\u5e74", f"{year-1}\u5e74")
        else:
            for sep in ("-", "\u2014", "\u2013", "\u81f3"):
                yield ("\u9879\u76ee", *note, *(f"{y}\u5e741{sep}{month}\u6708" for y in (year, year-1)))


def caption(rows, period):
    """One explicit duration and literal CNY unit, possibly on the same line as the preparer."""
    frames, units, companies = [], [], []
    at = 0
    for row in rows:
        token = row["text"]
        if token in duration(period):
            frames.append(token)
        else:
            match = PREPARER.match(token)
            if match:
                companies.append(match.group(1))
                token = token[match.end():]
            if token:
                entry = UNIT.fullmatch(token)
                if not entry:
                    break
                units.append((token, entry["first"] or entry["last"]))
        at += 1
    if len(frames) != 1:
        return "duration"
    if len(units) != 1 or len(companies) > 1:
        return "currency"
    found = []
    for pattern in layouts(period):
        if spans := original.bounds(rows[at:], pattern):
            found.append((pattern, spans))
    if len(found) != 1:
        return "headings"
    names, spans = found[0]
    width = 4 if period.endswith("0930") else 2
    return dict(width=width, positions=spans[-width:], left=spans[-width-1][-1], scale=SCALES[units[0][1]],
                issuer=pin(companies[0]) if companies else None, evidence=pin([frames, units, companies, names]))


def open_table(points, period, engine):
    lines = original.make_lines(points, engine)
    starts = [i for i, r in enumerate(lines) if explicit(r["text"], engine)]
    if len(starts) != 1 or not TITLE.fullmatch(lines[starts[0]]["text"]):
        return "title"
    start, = starts
    stop = next((i for i in range(start + 1, len(lines)) if heading(lines[i]["text"])), len(lines))
    index = next((i for i in range(start + 1, min(start + 16, stop)) if SALES.search(lines[i]["text"])), None)
    if index is None or lines[index]["page"] != lines[start]["page"]:
        return "revenue"
    head = caption(lines[start+1:index], period)
    if isinstance(head, str):
        return head
    return dict(head=head, title=lines[start]["page"], rows=lines[index:stop])


UNSIGNED = r"(?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]*|0)"
LITERAL = re.compile(r"(" + UNSIGNED + r")(?:\.([0-9]{2}))?")
TAIL = re.compile(r"(?:-|\(|[0-9])[0-9,.()\-]*[0-9)]$")
BEGIN = ("\u56db\u3001", "\u4e94\u3001", "\u516d\u3001", "1.", "1\u3001", "2.", "2\u3001", "\u5f52\u5c5e", "\u5c11\u6570")


def number(text):
    """Return an integer count of the smallest *printed* unit and the number of decimals."""
    if text.startswith("(") and text.endswith(")"):
        negative, absolute = True, text[1:-1]
    elif text.startswith("-"):
        negative, absolute = True, text[1:]
    else:
        negative, absolute = False, text
    m = LITERAL.fullmatch(absolute)
    if not m:
        return
    frac = m[2] or ""
    count = int(m[1].replace(",", "") + frac)
    if negative and not count:
        return
    return (-count if negative else count), len(frac)


def suffix(row):
    """Keep the entire numeric suffix. A non-standard sign is never stripped to rescue an amount."""
    match = TAIL.search(row["text"])
    if not match or not re.search("[0-9]", match[0]):
        return
    before, tail = row["text"][:match.start()], match[0]
    if before.endswith(("+", "\u2212", "\u2014", "\u2013", "\uff0d", "(", ",", ".")):
        return
    return before, tail


def locate(rows):
    """Locate all label candidates before consulting the other reader or checking the sums."""
    output = {k: [] for k in original.LABELS}
    for i, first in enumerate(rows):
        if not first["text"].startswith(BEGIN):
            continue
        if i and original.DETACHED.fullmatch(rows[i-1]["text"]):
            continue
        label, line, end = "", None, -1
        for j in range(i, min(i+5, len(rows))):
            row = rows[j]
            if row["page"] != first["page"] or original.DETACHED.fullmatch(row["text"]):
                break
            parts = suffix(row)
            if parts:
                if line is not None:
                    break
                label += parts[0]
                line, end = row, j
            else:
                label += row["text"]
            if not line or j + 1 < len(rows) and original.DETACHED.fullmatch(rows[j+1]["text"]):
                continue
            matches = [k for k, regex in original.LABELS.items() if regex.fullmatch(original.LOSS.sub("", label))]
            if not matches:
                continue
            kind, = matches
            output[kind].append(dict(start=i, stop=j, at=end, line=line, label=pin(label), rows=rows[i:j+1]))
            break
    for name, hits in output.items():
        if len(hits) != 1:
            return "multiple_" + name if hits else "no_" + name
    net, parent, minority = triples = [v[0] for v in output.values()]
    if not (net["stop"] < parent["start"] <= net["stop"] + 14 and parent["stop"] + 1 == minority["start"]
            and parent["line"]["page"] == minority["line"]["page"]):
        return "order"
    return triples


def glyphs(line, width):
    """Group contiguous numeric glyphs by their actual left edges. No inferred or empty columns."""
    parts = suffix(line)
    if not parts or not all(len(t) == 1 for x, t in line["runs"]):
        return
    first = len(parts[0])
    cells = []
    for i, (x, token) in enumerate(line["runs"][first:], first):
        if not cells or x - cells[-1][-1][0] > 14:
            cells.append([])
        elif x <= cells[-1][-1][0]:
            return
        cells[-1].append((x, token, i))
    if len(cells) != width:
        return
    values = [number("".join(t for x, t, i in cell)) for cell in cells]
    if None in values or len({v[1] for v in values}) != 1:
        return
    return dict(values=[v[0] for v in values], decimals=values[0][1],
                starts=[cell[0][2] for cell in cells], spans=[[cell[0][0], cell[-1][0]] for cell in cells])


def other_columns(other, line, measured):
    """Check each text-run start independently, without dividing a run between monetary columns."""
    if (line["text"] != other["text"] or line["page"] != other["page"] or abs(line["y"] - other["y"]) > 7
            or any("".join(t for x, t in r["runs"]) != r["text"] for r in (line, other))):
        return False
    starts = measured["starts"]
    offset, previous, matched = 0, -1, []
    for x, token in other["runs"]:
        if not token or x <= previous or any(offset < k < offset + len(token) for k in starts):
            return False
        if offset >= starts[0] and abs(line["runs"][offset][0] - x) > 5:
            return False
        if offset in starts:
            matched.append(offset)
        previous, offset = x, offset + len(token)
    return matched == starts and offset == len(line["text"])


def boundary(item):
    result = -1
    for k, r in enumerate(item["rows"], item["start"]):
        before = len(suffix(r)[0]) if k == item["at"] else len(r["text"])
        n = 0
        for x, t in r["runs"]:
            if n < before:
                result = max(result, x)
            n += len(t)
    return result


def accounting(rows, scale):
    precision = {row["decimals"] for row in rows}
    require(scale in SCALES.values() and len(rows) == 3, "Different scale or component count")
    if len(precision) != 1 or not precision <= {0, 2}:
        return "precision"
    decimals, = precision
    step = scale * (100 if decimals == 0 else 1)
    net, owner, minority = [r["values"] for r in rows]
    if len(net) not in (2, 4) or not len(net) == len(owner) == len(minority):
        return "columns"
    residual = [a - b - c for a, b, c in zip(net, owner, minority, strict=True)]
    exact = not any(residual)
    verdict = ("exact" if step == 1 else "coarse") if exact else "allocation"
    values = [[amount(v * step) for v in r] for r in (net, owner, minority)]
    result = dict(result=verdict, precision=decimals, step_fen=step, columns=len(owner), money=pin(values),
                  residual=[v != 0 for v in residual], difference=pin(residual))
    if exact:
        result["printed"] = values[1][-2:]
    return result


def check(points, period, primary):
    require(primary in SOURCE and period[4:] in ("0331", "0630", "0930", "1231")
            and tuple(READERS) == ("pdfium", "pypdf"), "Wrong exception or engine order")
    tables = [open_table(points, period, engine) for engine in READERS]
    return reconcile(points, tables, primary == "scaled", locate)


def reconcile(points, tables, scaled, locator):
    """Require identical headings, aligned signed cells and a complete independent reconciliation."""
    require(len(tables) == 2 and isinstance(scaled, bool), "Missing independent reading")
    headers = [t if isinstance(t, str) else pin([t["title"], t["head"]["evidence"]]) for t in tables]
    out = dict(headings=headers)
    if headers[0] != headers[1]:
        return dict(out, result="reader_header")
    if isinstance(tables[0], str):
        return dict(out, result=tables[0])
    a, b = tables
    h = a["head"]
    require(all(h[k] == b["head"][k] for k in ("width", "scale", "issuer")) and a["title"] == b["title"],
            "Different header")
    out.update(scale=h["scale"], issuer=h["issuer"], title=a["title"])
    if scaled != (h["scale"] > 1):
        return dict(out, result="scale_conflict")
    hits = [locator(t["rows"]) for t in tables]
    out["readers"] = [v if isinstance(v, str) else "located" for v in hits]
    if out["readers"][0] != out["readers"][1]:
        return dict(out, result="reader_row")
    if isinstance(hits[0], str):
        return dict(out, result=hits[0])
    raw, recorded = hits
    out["rows"] = [pin(v) for v in hits]
    verified = []
    for left, right in zip(raw, recorded, strict=True):
        if left["label"] != right["label"]:
            return dict(out, result="label")
        data = glyphs(left["line"], h["width"])
        if not data:
            return dict(out, result="monetary")
        if not other_columns(right["line"], left["line"], data):
            return dict(out, result="text_runs")
        verified.append(dict(data, left=max(boundary(left), boundary(right))))
    if not all(original.positions(t["head"], verified) for t in tables):
        return dict(out, result="alignment")
    start, end = a["title"], raw[-1]["line"]["page"]
    if any(not points.get(i, {}).get(r) for i in range(start, end + 1) for r in READERS):
        return dict(out, result="empty_page")
    result = accounting(verified, h["scale"])
    if isinstance(result, str):
        return dict(out, result=result)
    return dict(out, **result, page=raw[1]["line"]["page"])
