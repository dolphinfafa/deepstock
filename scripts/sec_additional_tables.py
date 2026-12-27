"""Second reading of two specific HTML layouts. Never alter the original table or the matched EPS positions."""
from __future__ import annotations

from collections import defaultdict
import re

from scripts.report_sec_attachment_spacing import HIDDEN, control
from scripts.report_sec_exhibit_eps import grid
from scripts.report_sec_exhibit_only import pin, require
from scripts.report_sec_exhibit_pairs import HIDE, SKIP, IndependentTable, cell_proof


COLLAPSE = re.compile(r"\s*visibility\s*:\s*collapse\s*;?\s*", re.I)
WIDTH = re.compile(r"\s*width\s*:\s*(?:\d+(?:\.\d+)?|\.\d+)%\s*;?\s*(?:box-sizing\s*:\s*content-box\s*;?)?\s*", re.I)


TAGS = {"table", "tr", "td", "p", "font", "br", "div"}
ATTRS = {"style", "colspan", "rowspan"}
ALTERNATE = re.compile(r"(?:^|;)\s*(?:content|opacity|transform|text-indent|position|clip(?:-path)?)\s*:|url\s*\(", re.I)


def known(tag, names, style):
    return (tag in TAGS and set(names) <= (ATTRS if tag == "td" else {"style"})
            and all(not ALTERNATE.search(prop) or
                    re.fullmatch(r"\s*(?:text-indent\s*:\s*(?:0|\d(?:\d)?(?:\.\d+)?pt)|position\s*:\s*relative)\s*",
                                 prop, re.I) for prop in style.split(";")))


class Table(IndependentTable):
    """Retain the errors of the original independent parser. Record row spans before any reconstruction."""

    def __init__(self, ordinal):
        super().__init__(ordinal, empty_controls=True)
        self.head = []
        self.spans = {}
        self.other = []

    def handle_starttag(self, tag, attrs):
        if not self.ended and self.depth == 1:
            data = {k: v or "" for k, v in attrs}
            style = data.get("style", "")
            row, cell = len(self.rows), len(self.row or [])
            if not known(tag, data, style):
                self.other.append([row, cell, "unknown_content"])
            if len(data) != len(attrs):
                self.other.append([row, cell, "duplicate_attribute"])
            if tag in SKIP or "hidden" in data or HIDE.search(style):
                if tag == "tr" and set(data) == {"style"} and COLLAPSE.fullmatch(style):
                    self.head.append(row)
                elif not (tag == "td" and HIDDEN.search(style) and "hidden" not in data
                          and "visibility" not in style.lower() and self.row is not None):
                    self.other.append([row, cell, tag])
            if tag in {"td", "th"} and data.get("rowspan", "1") != "1":
                if tag == "td" and data["rowspan"] == "2" and data.get("colspan") == "3":
                    self.spans[row, cell] = 2
                else:
                    self.other.append([row, cell, "different_span"])
        super().handle_starttag(tag, attrs)


def reconstruct(rows, spans, omitted=(), *, drop_head=False):
    """Project consecutive columns, skipping only reserved slots. No element may overlap an earlier span."""
    occupied = defaultdict(set)
    output, address = [], {}
    require(set(spans).isdisjoint(omitted), "Hidden percentage header")
    for n, row in enumerate(rows):
        items = []
        x = 0
        for i, (lo, hi, text) in enumerate(row):
            if (n, i) in omitted or (not n and drop_head):
                require(not text, "Cannot remove non-empty content")
                continue
            while x in occupied[n]:
                x += 1
            stop = x + hi - lo
            require(0 <= x < stop <= 512 and not occupied[n].intersection(range(x, stop)),
                    "Overlapping or excessive column width")
            if (n, i) in spans:
                require(spans[n, i] == 2 and n + 1 < len(rows) and text == "Percentage Change" and stop == x + 3,
                        "Unexpected spanning label or scope")
                occupied[n + 1].update(range(x, stop))
            address[n, i] = (len(items), [x, stop])
            items.append((x, stop, text))
            x = stop
        output.append(items)
    require(set(spans) <= address.keys(), "Unplaced spanning cell")
    return output, address


def blanks(row):
    """Only a completely empty first row of width declarations qualifies for this diagnostic."""
    if (row.tag != "tr" or set(row.attrib) != {"style"} or not COLLAPSE.fullmatch(row.get("style", ""))
            or not len(row) or any(t.strip() for t in row.itertext())):
        return False
    return all(x.tag == "td" and not len(x) and set(x.attrib) == {"style"} and WIDTH.fullmatch(x.get("style"))
               for x in row)


def inspect(raw, ordinal):
    from lxml import etree

    tree = etree.HTML(raw.encode("utf-8"), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
    require(tree is not None and ordinal >= 0, "No exhibit table")
    indexed = list(tree.iter("table"))
    require(ordinal < len(indexed), "Missing exhibit table")
    table = indexed[ordinal]
    require(all(known(n.tag, n.attrib, n.get("style", "")) for n in table.iter()), "Unexpected table content")
    existing = grid(table)
    reader = Table(ordinal)
    reader.feed(raw)
    reader.close()
    head = reader.head == [0]
    require(not reader.other and reader.ended and reader.row is None and reader.cell is None
            and not reader.collapsed_rows and existing and (head or not reader.head), "Unrecognized markup")
    if head:
        require(reader.invalid == {"hidden_element"} and not reader.removed and not reader.spans,
                "Other markup on a width row")
    else:
        require(reader.invalid == {"rowspan"} and len(reader.spans) == 2 and reader.removed
                and len({i for i, _ in reader.spans}) == 1, "Unrecognized spanning table")
    source, _ = reconstruct(reader.rows, reader.spans)
    trs = list(table.iter("tr"))
    require(len(existing) == len(trs) == len(source), "Different row count")
    for n, (tr, physical, original) in enumerate(zip(trs, source, existing, strict=True)):
        if head and n == 0:
            require(blanks(tr), "Nonempty or uncertain width declaration")
        elements = [node for node in tr if node.tag in ("td", "th")]
        require(len(elements) == len(original) == len(physical), "Different cell count")
        for i, (node, a, b) in enumerate(zip(elements, physical, original, strict=True)):
            removed = (n, i) in reader.removed
            require((node.get("rowspan", "1") == str(reader.spans.get((n, i), 1)))
                    and removed == bool(HIDDEN.search(node.get("style", ""))) and a[:2] == b[:2],
                    "Different hidden or spanning cell")
            if removed:
                require(not a[2] and b[2] is None and control(node, True, False), "Unverified hidden control")
            else:
                require(a[2] == b[2], "Different independently read text")
    projected, positions = reconstruct(reader.rows, reader.spans, reader.removed, drop_head=head)
    spans = [[*k, v] for k, v in sorted(reader.spans.items())]
    require(any("$" in c for r in source for _, _, c in r), "No printed currency")
    controls = [[n, i, a, b] for n, row in enumerate(source) for i, (a, b, _) in enumerate(row)
                if (head and n == 0) or (n, i) in reader.removed]
    evidence = dict(controls=controls, layout="width_row" if head else "percentage", rows=len(source),
                    empty=len(source[0]) if head else 0, removed=sorted([list(k) for k in reader.removed]),
                    spans=spans, physical=pin(source), original=pin(existing), displayed=pin(projected))
    return source, projected, positions, evidence


def read(tables, pair):
    source, visible, positions, _ = tables
    checked = []
    for item in pair:
        row, cell = item["row"], item["cell"]
        before = cell_proof(source, item)
        if before != "verified":
            return before
        if (row, cell) not in positions:
            return "hidden_cell"
        i, column = positions[row, cell]
        for n in range(row):
            for j, (a, b, text) in enumerate(source[n]):
                if not text or not re.search(r"\b(?:20[12]\d|ended|ending|quarters?|months?|weeks?|years?|change)\b",
                                             text, re.I):
                    continue
                x, y = positions[n, j][1]
                prev = a <= item["column"][0] and item["column"][1] <= b
                now = x <= column[0] and column[1] <= y
                if prev != now or (prev and item["column"][0] - a != column[0] - x):
                    return "header_displaced"
        shown = cell_proof(visible, dict(item, column=column, cell=i))
        if shown != "verified":
            return "display_" + shown
        checked.append(column)
    return "verified" if len(checked) == 2 and checked[0] == checked[1] else "display_column"
