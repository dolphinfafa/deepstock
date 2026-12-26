"""Read page geometry and exact signed money cells on the original PDF bytes."""
from __future__ import annotations

from dataclasses import dataclass
import math
import re
import subprocess
from xml.etree import ElementTree

from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_statement_evidence import require

SIGNED = re.compile(r"(-?)([1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]{3,})\.([0-9]{2})")
SHARE = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
PARENT = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"
TARGETS = {s + unit: s for s in (SHARE, PARENT) for unit in ("", "(\u5143)")}


@dataclass(frozen=True)
class Word:
    x: float
    y: float
    right: float
    bottom: float
    value: str

    def box(self):
        return [round(t, 2) for t in (self.x, self.y, self.right, self.bottom)]


def page_tree(raw):
    """Parse only Poppler's page output. A legacy title may contain invalid XML control bytes."""
    require(raw.count(b"<doc>") == raw.count(b"</doc>") == 1 and b"</head>" in raw.split(b"<doc>")[0],
            "Unexpected document boundaries")
    doc = raw[raw.index(b"<doc>"):raw.index(b"</doc>") + len(b"</doc>")]
    return ElementTree.fromstring(b'<html xmlns="http://www.w3.org/1999/xhtml">' + doc + b"</html>")


def geometry(path, first, last):
    require(1 <= first <= last and last - first <= 2, "Bounded PDF page request required")
    raw = subprocess.run(["pdftotext", "-bbox-layout", "-f", str(first), "-l", str(last), str(path), "-"],
                         check=True, capture_output=True, timeout=90).stdout
    tree = page_tree(raw)
    pages = {}
    for n, page in enumerate((p for p in tree.iter() if p.tag.endswith("}page")), first):
        words = []
        for token in page.iter():
            if not token.tag.endswith("}word") or not token.text:
                continue
            bounds = [float(token.get(k)) for k in ("xMin", "yMin", "xMax", "yMax")]
            require(all(math.isfinite(v) for v in bounds) and bounds[0] <= bounds[2] and bounds[1] <= bounds[3],
                    "Invalid bounding box")
            value = norm(token.text).replace("\u2212", "-")
            if value:
                words.append(Word(*bounds, value))
        pages[n] = sorted(words, key=lambda w: (w.y, w.x))
    require(len(pages) == last - first + 1, "Missing statement page")
    return pages


def money_cell(parts):
    """Permit a single right-aligned wrap. Require the sign on the first fragment."""
    if len(parts) not in (1, 2):
        return
    if len(parts) == 2:
        a, b = parts
        if not (7 <= b.y - a.y <= 19 and abs(a.right - b.right) <= 1.75 and b.x >= a.x - 1.75
                and re.fullmatch(r"-?[0-9][0-9,]*\.?[0-9]?", a.value)
                and re.fullmatch(r"(?:[0-9]{1,2}|[0-9]{0,3}\.[0-9]{2})", b.value)
                and (a.value.endswith(",") or "." in a.value or b.value.startswith("."))
                and not SIGNED.fullmatch(a.value)):
            return
    value = "".join(w.value for w in parts)
    hit = SIGNED.fullmatch(value)
    if hit:
        return int(hit[2].replace(",", "") + hit[3]) * (-1 if hit[1] else 1)


def label_run(words, first):
    """Reassemble the full left-hand label only in one vertical track."""
    if first.x > 170 or not first.value.startswith("\u5f52\u5c5e"):
        return
    run, label = [first], first.value
    for _ in range(6):
        if label in TARGETS:
            return run
        if not any(k.startswith(label) for k in TARGETS):
            return
        next_line = [w for w in words if abs(w.x - first.x) < 2 and 7 <= w.y - run[-1].y <= 21]
        if len(next_line) != 1:
            return
        run.append(next_line[0])
        label += run[-1].value


def year_boxes(words, year):
    """Require a header year followed by an explicit year unit on the same baseline."""
    result = []
    for w in words:
        if w.value in (year + "\u5e74", year + "\u5e74\u5ea6"):
            result.append(w)
        elif w.value == year:
            suffix = [u for u in words if abs(u.y - w.y) <= 3 and -1 < u.x - w.right < 6
                      and u.value in ("\u5e74", "\u5e74\u5ea6")]
            if len(suffix) == 1:
                result.append(Word(w.x, w.y, suffix[0].right, w.bottom, year + "\u5e74"))
    return result


def annual_header(words, label, year, parent):
    """Return the current column and the immediately following comparative header."""
    x1 = max(w.right for w in label)
    headers = []
    if parent:
        first = [w for w in words if w.value in {"\u672c\u5e74\u91d1\u989d", "\u672c\u671f\u91d1\u989d"}]
        prior = [w for w in words if w.value in {"\u4e0a\u5e74\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d"}]
        titles = [w for w in words if w.value == "\u5408\u5e76\u5229\u6da6\u8868"]
        first = [w for w in first if any(t.y < d.y < w.y for t in titles for d in year_boxes(words, year))]
    else:
        first, prior = year_boxes(words, year), year_boxes(words, str(int(year) - 1))
    for cur in first:
        for prev in prior:
            if cur.x < x1 - 1 or not 32 < prev.x - cur.x < 160 or abs(prev.y - cur.y) > 28:
                continue
            if not parent and any(w.value in ("\u7b2c\u4e00\u5b63\u5ea6", "\u7b2c\u4e8c\u5b63\u5ea6", "\u7b2c\u4e09\u5b63\u5ea6", "\u7b2c\u56db\u5b63\u5ea6", "\u672c\u5b63\u5ea6")
                                  and abs(w.y - cur.y) < 30 for w in words):
                continue
            headers.append((cur, prev))
    if len(headers) == 1:
        return headers[0]


def first_column(words, label, header):
    """Never search for an expected number or switch columns after a failed read."""
    left = max(w.right for w in label)
    top, bottom = label[0].y - 6, label[-1].y + 11
    zone = [w for w in words if w.x > left - 0.5 and top <= w.y < bottom]
    if not zone:
        return
    current, following = header
    lead = min(zone, key=lambda w: w.x)
    if lead.x > current.right + 8 or lead.right < current.x - 2 or lead.right >= following.x - 2:
        return
    parts = [w for w in zone if w.x < lead.right + 1.75]
    tail = [w for w in zone if w not in parts]
    if not tail or min(w.x for w in tail) - lead.right < 2.5:
        return
    adjacent = min(tail, key=lambda w: w.x)
    if not re.match(r"^-?[0-9]", adjacent.value) or adjacent.x > following.right + 10:
        return
    parts.sort(key=lambda w: (w.y, w.x))
    value = money_cell(parts)
    if value is not None:
        return value, parts


def annual_cells(page, previous, year):
    """Use yuan on the indicated row or in the header of this table."""
    cells = []
    for start in page:
        label = label_run(page, start)
        if not label:
            continue
        heading = "".join(w.value for w in label)
        parent = TARGETS[heading] == PARENT
        adjacent = start.y < 135
        before = [w for w in (previous if adjacent else page) if
                  (w.y > 540 if adjacent else 13 < start.y - w.y < (595 if parent else 160))]
        header = annual_header(before, label, year, parent)
        if not header:
            continue
        relevant = [w for w in before if w.y > header[0].y - 70]
        if any(k in w.value for w in relevant for k in ("\u4e07\u5143", "\u5343\u5143", "\u767e\u4e07", "\u6a21\u62df", "\u5907\u8003")):
            continue
        if not heading.endswith("(\u5143)") and not any(w.value in ("\u5355\u4f4d:\u5143", "\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143") for w in relevant):
            continue
        reading = first_column(page, label, header)
        if reading:
            signed, parts = reading
            cells.append(dict(fen=signed, form="consolidated" if parent else "summary", adjacent=adjacent,
                              label=[w.box() for w in label], header=[w.box() for w in header],
                              cell=[w.box() for w in parts]))
    return cells
