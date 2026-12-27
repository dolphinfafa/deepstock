"""Check narrow, printed alternatives to a single EPS label. Never derive another concept or value."""
from __future__ import annotations

from decimal import Decimal
import re

from scripts import report_sec_exhibit_eps as first
from scripts.report_sec_attachment_spacing import confirm
from scripts.report_sec_exhibit_only import pin, positions, previous, redacted, require, verify
from scripts.report_sec_exhibit_pairs import IndependentTable, cell_proof, dated, printed


ASSUMING = "Earnings per share of common stock - assuming dilution"
COMMON = "Earnings per share of common stock - basic"
CREDIT = "earnings per share attributable to Steel Dynamics, Inc. stockholders"
CONVERSIONS = ", including the effect of assumed conversions when dilutive"
SHARES = "Weighted average common shares outstanding"
CONTEXT = "Net income per share attributable to the Company:"
PATTERNS = {"basic": re.compile(r"\bbasic\b", re.I),
            "diluted": re.compile(r"\b(?:diluted|assuming dilution)\b", re.I)}
COUNT = re.compile(r"\b(?:shares outstanding|weighted|share count|average|number of shares)\b", re.I)


def tables(raw):
    from lxml import etree
    root = etree.HTML(raw.encode("utf-8"), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
    require(root is not None, "Missing supplement attachment")
    return root, list(root.iter("table"))


def mentions(bodies, anchor):
    """Literal inventory only. It cannot supply a second measured EPS concept."""
    role = "diluted" if anchor["kind"] == "basic" else "basic"
    pattern = PATTERNS[role]
    out = {}
    for key, raw in bodies.items():
        root, all_tables = tables(raw)
        found = len(pattern.findall(" ".join(root.itertext())))
        tags = []
        for i, t in enumerate(all_tables):
            if not pattern.search(" ".join(t.itertext())):
                continue
            where = "other_document" if key != anchor["version"] else (
                "same_table" if i == anchor["table"] else "other_table")
            grid = first.grid(t)
            if not grid:
                tags.append(dict(where=where, table=i, reason="structure"))
            for n, row in enumerate(grid):
                text = " ".join(v for _, _, v in row if v)
                if not pattern.search(text):
                    continue
                label = first.label(row)
                what = ("other_cell" if not pattern.search(label) else "shares" if COUNT.search(label)
                        else "combined" if all(re.search(r"\b" + k + r"\b", label, re.I) for k in PATTERNS)
                        else "caption")
                tags.append(dict(where=where, table=i, row=n, label=pin(label), reason=what,
                                 amounts=sum(first.dollars(row, z) is not None for z in range(len(row))),
                                 recognized=bool(first.concept(grid, n))))
        out[key] = dict(literal=found, locations=tags)
    return out


def signature(grid, i):
    """Only the registered labels on the original rows qualify. A duplicate caption is a veto."""
    labels = [first.label(r) for r in grid]
    if not 0 <= i < len(labels):
        return
    name = labels[i]
    if name == COMMON and labels[i+1:i+2] == [ASSUMING]:
        mode, j, start = "assuming", i + 1, i + 1
    elif name == "Basic " + CREDIT and labels[i+1:i+5] == ["", SHARES, "", "Diluted " + CREDIT + CONVERSIONS]:
        if any(v for n in (i+1, i+3) for _, _, v in grid[n]):
            return
        mode, j, start = "conversions", i + 4, i + 4
    elif i and labels[i-1:i+5] == [CONTEXT, "- Basic", "", "", "", "- Diluted"]:
        if any(v is not None for n in range(i+1, i+4) for _, _, v in grid[n]):
            return
        mode, j, start = "spacing", i + 4, i - 1
    else:
        return
    if mode == "spacing":
        # The same two labels can occur a second time under a share count, never EPS.
        if (labels.count(CONTEXT) != 1 or
                labels[j+1:j+4] != ["Average number of shares outstanding:", "- Basic", "- Diluted"] or
                labels.count(name) != 2 or labels.count(labels[j]) != 2):
            return
    elif labels.count(labels[j]) != 1 or labels.count(name) != 1:
        return
    return mode, j, start


def independent(raw, table, number, grid, mode, i):
    """Re-read every cell and span from the HTML stream. Hidden spacing must be physically empty."""
    reader = IndependentTable(number, empty_controls=True)
    reader.feed(raw)
    reader.close()
    if not reader.valid():
        return "structure", [], []
    if mode == "spacing":
        reason, views, controls = confirm(raw, table, number, grid)
        if (reason != "empty" or reader.rows != views
                or not all(views[n] and all((n, k) in reader.removed or n in reader.collapsed_rows
                    for k in range(len(views[n]))) for n in range(i+1, i+4))):
            return "controls", [], []
        return "confirmed", views, controls
    if reader.collapsed_rows or reader.removed or reader.rows != grid:
        return "difference", [], []
    return "confirmed", reader.rows, []


def partner(grid, location, j, start):
    """Locate the same column through actual spans. Require explicit USD and the same date heading."""
    n = location["row"]
    row = grid[j]
    column = location["column"]
    indexes = [k for k, (a, b, _) in enumerate(row) if [a, b] == column]
    if len(indexes) != 1:
        return "column", None
    k = indexes[0]
    value = first.dollars(row, k)
    if value is None:
        return "amount", None
    for line, cell in ((row, k), (grid[n], location["cell"])):
        if not cell or line[cell-1][2] != "$" or any(v is None for _, _, v in line):
            return "dollar", None
    header = first.header(grid, j, *column)
    if not header or tuple(header[:2]) != (location["form"], location["end"]) or header[2] != location["headings"]:
        return "time", None
    label = pin([first.label(grid[z]) for z in range(start, j+1)])
    return "located", dict(table=location["table"], row=j, start=start, column=column, cell=k, kind="diluted",
                           form=location["form"], end=location["end"], signed=value, headings=header[2],
                           label_sha=label, version=location["version"])


def alias(grid, pair):
    """The ordinary independent proof requires the word diluted. Check the full alternative without editing it."""
    a, b = pair
    if (cell_proof(grid, a) != "verified" or a["kind"] != "basic" or b["kind"] != "diluted"
            or a["row"] + 1 != b["row"] or a["column"] != b["column"] or a["end"] != b["end"]
            or a["form"] != b["form"] or first.label(grid[a["row"]]) != COMMON):
        return "basic"
    row = grid[b["row"]]
    k = b["cell"]
    if not row or row[0][2] != ASSUMING or not 1 <= k < len(row) or row[k-1][2] != "$":
        return "alias_label"
    left, right, raw = row[k]
    token = printed(raw)
    if [left, right] != b["column"] or token is None or token.as_tuple() != Decimal(b["signed"]).as_tuple():
        return "alias_value"
    if not dated(grid, b["row"], b["column"], b["form"], b["end"]):
        return "alias_date"
    suffix = next((v for _, _, v in row[k+1:] if v), "")
    if suffix.startswith((")", "%")):
        return "alias_sign"
    return "verified"


def attempt(raw, anchor, locations):
    number, row = anchor["table"], anchor["row"]
    table = tables(raw)[1][number]
    grid = first.grid(table)
    item = signature(grid, row) if anchor["kind"] == "basic" else None
    if not item:
        return dict(rule="none", current="withheld", earlier="withheld", paired=False)
    mode, j, start = item
    result = dict(rule=mode, current="withheld", earlier="withheld", paired=False, grid=pin(grid))
    text = " ".join(v for line in grid for _, _, v in line if v)
    if first.AVOID.search(text) or first.FOREIGN.search(text):
        return dict(result, current="noncomparable")
    status, independent_grid, controls = independent(raw, table, number, grid, mode, row)
    if status != "confirmed":
        return dict(result, current=status)
    result.update(controls=controls, independent=pin(independent_grid))
    partners = []
    for origin in locations:
        if (origin["kind"], origin["version"], origin["table"], origin["row"]) != (
                "basic", anchor["version"], number, row):
            return dict(result, current="different_rows")
        reason, cell = partner(grid, origin, j, start)
        if not cell:
            return dict(result, current=reason)
        partners.append(cell)
    all_cells = locations + partners
    reason, main = positions(all_cells, anchor["end"])
    if not main:
        return dict(result, current=reason)
    why, prior = previous(all_cells, anchor["end"], main)
    result.update(main=redacted(main), prior=redacted(prior), eligible=why)

    def audit(pair):
        if mode == "assuming":
            return alias(independent_grid, pair)
        return verify(raw, pair)[1]

    now, then = audit(main), audit(prior) if prior else "withheld"
    return dict(result, current=now, earlier=then, paired=now == then == "verified")
