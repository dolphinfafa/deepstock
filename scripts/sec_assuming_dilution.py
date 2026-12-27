"""Strict two-duration, two-year common-stock EPS check for the registered Honeywell case only."""
from __future__ import annotations

from decimal import Decimal
import re

from scripts.capture_sec_periodic_pairs import pin
from scripts.report_sec_eps_comparisons import ancestor, body, shown, statement
from scripts.report_sec_exhibit_eps import grid
from scripts.report_sec_exhibit_only import KINDS, require, token
from scripts.report_sec_exhibit_pairs import IndependentTable
from scripts.report_sec_periodic_eps import scan, select
from scripts.report_sec_periodic_sections import check_facts, structural

ISSUER = 773840
HEAD = ["HONEYWELL INTERNATIONAL INC.", "CONSOLIDATED STATEMENT OF OPERATIONS", "(Unaudited)"]
PREFIX = "Earnings per share of common stock\u2014"
LABELS = {"basic": PREFIX + "basic", "diluted": PREFIX + "assuming dilution"}
OWNER = "Net income attributable to Honeywell"
DATES = ["2023-06-30", "2024-06-30"]
SALES = "Product sales"
FORBID = re.compile(r"(?:visibility|opacity|position|clip|transform)\s*:|display\s*:\s*none|"
                    r"font-size\s*:\s*0(?:\D|$)|color\s*:\s*transparent", re.I)
COLUMNS = (3, 9, 15, 21)


class Corner(IndependentTable):
    """The second heading row starts after one empty 3x2 cell. Retain every other rejection."""

    def __init__(self, ordinal):
        super().__init__(ordinal)
        self.merged = False

    def handle_data(self, data):
        if self.depth == 1 and self.cell is None and data.strip():
            self.invalid.add("text_between_cells")
        super().handle_data(data)

    def handle_starttag(self, tag, attrs):
        if self.depth == 1:
            values = dict(attrs)
            if len(values) != len(attrs):
                self.invalid.add("duplicate_attribute")
            if "rowspan" in values:
                if (tag == "td" and not self.merged and len(self.rows) == 1 and self.row == []
                        and values["rowspan"] == "2" and values.get("colspan") == "3"):
                    self.merged = True
                    attrs = [(k, v) for k, v in attrs if k != "rowspan"]
                else:
                    self.invalid.add("extra_merge")
        super().handle_starttag(tag, attrs)
        if self.depth == 1 and tag == "tr" and self.merged and len(self.rows) == 2:
            self.column_index = 3


def primary(doc):
    matches = []
    for i, table in enumerate(doc.iter("table")):
        parent = table.getparent()
        heads = list(parent.itersiblings(preceding=True))[:3][::-1]
        if len(heads) != 3 or [body(e) for e in heads] != HEAD:
            continue
        require(ancestor(table, "table") is None and parent.tag == "div" and len(parent.findall(".//table")) == 1
                and not body(parent).replace(body(table), "", 1).strip(), "Nested or ambiguous statement")
        for element in [*heads, parent]:
            require(all(shown(k) and not FORBID.search(k.get("style", "")) and k.get("aria-hidden") is None
                        and k.get("disabled") is None and k.get("class") is None
                        for k in [*element.iterancestors(), *element.iter()]),
                    "Hidden or disabled element")
        matches.append((i, table))
    require(len(matches) == 1, "No unique consolidated earnings table")
    return matches[0]


def heading(year):
    y, last = str(year), str(year - 1)
    return [
        [(j, j + 1, "") for j in range(24)],
        [(0, 3, ""), (3, 12, "Three Months Ended June 30,"), (12, 15, ""), (15, 24, "Six Months Ended June 30,")],
        [(3, 6, y), (6, 9, ""), (9, 12, last), (12, 15, ""), (15, 18, y), (18, 21, ""), (21, 24, last)],
        [(0, 3, ""), (3, 24, "(Dollars in millions, except per share amounts)")],
    ]


def inspect_grid(raw, index, table, year):
    stream = Corner(index)
    stream.feed(raw)
    stream.close()
    tree = grid(table)
    require(stream.valid() and stream.merged and tree == stream.rows and len(tree) >= 9,
            "Unmatched statement grids")
    require(all(e.tag in ("tr", "td", "ix:nonfraction", "span", "table") for e in table.iter())
            and all(r and r[-1][1] == 24 for r in tree) and tree[:4] == heading(year), "Invalid statement headings")
    require(all(r[0][:2] == (0, 3) for r in tree[4:]) and tree[4][0][2] == SALES
            and [r[0][2] for r in tree[-3:]] == [OWNER, *LABELS.values()]
            and not any(re.search(r"\b(?:eps|per share|dilut\w*|basic|adjusted|class [ab])\b", r[0][2], re.I)
                        for r in tree[4:-2]), "Extra or unrelated EPS labels")
    return tree


def check_row(row, kind):
    expected = [(0, 3, LABELS[kind])]
    for start in COLUMNS:
        at = len(expected)
        require(len(row) >= at + 3 and re.fullmatch(r"(?:0|[1-9][0-9]*)\.[0-9]{2}", row[at + 1][2] or ""),
                "Missing or ambiguous printed cents")
        expected.extend([(start, start + 1, "$"), (start + 1, start + 2, row[at + 1][2]),
                         (start + 2, start + 3, "")])
        if start != COLUMNS[-1]:
            expected.append((start + 3, start + 6, ""))
    require(row == expected, "Different currency, punctuation or EPS column")


def tagged(fact, node, cell, kind, start, end, value):
    require(fact and fact["state"] == "parsed" and fact["concept"] == kind and not fact["hidden"]
            and fact["start"] == start and fact["end"] == end and Decimal(fact["signed"]) == Decimal(value)
            and fact["scale"] == "0" and fact["decimals"] == "2" and fact["format"] is None
            and fact["unit"] == "usdPerShare", "Different signed concept, unit or period")
    require(node.get("name") == "us-gaap:EarningsPerShare" + kind.title() and fact["id"] == node.get("id")
            and fact["id"] and fact["context"] == node.get("contextref") and fact["unit"] == node.get("unitref")
            and node.get("sign") is None and not len(node) and node.text == value == body(cell)
            and ancestor(node, "td") == cell and shown(node), "Changed inline EPS position")
    return dict(fact=fact["i"], id=fact["id"], context=fact["context"], start=start, end=end, amount=token(value))


def verify(raw, source):
    from lxml import etree

    require(source["form"] == "10-Q" and source["period"] in DATES and int(source["cik"]) == ISSUER,
            "Outside the registered issuer or quarter")
    identity = structural(raw)["facts"]
    require(check_facts(identity, source) == "single", "Ambiguous document identity")
    terms = scan(raw, source)
    facts = {e["i"]: e for e in terms}
    doc = etree.HTML(raw.encode("utf-8"), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
    order = {node: i for i, node in enumerate(doc.iter("ix:nonfraction"), 1)}
    year = int(source["period"][:4])
    ordinal, table = primary(doc)
    rows = inspect_grid(raw, ordinal, table, year)
    entries = []
    for kind, row in zip(KINDS, [len(rows) - 2, len(rows) - 1], strict=True):
        check_row(rows[row], kind)
        tr = list(table.iter("tr"))[row]
        cells = tr.findall("td")
        require(len(cells) == len(rows[row]) and len(list(tr.iter("ix:nonfraction"))) == 4, "Extra amount")
        for j, start in enumerate(COLUMNS):
            y = str(year - j % 2)
            a, b = y + ("-04-01" if j < 2 else "-01-01"), y + "-06-30"
            k = 2 + 4 * j
            tags = list(cells[k].iter("ix:nonfraction"))
            require(len(tags) == 1, "Duplicate or missing inline amount")
            node = tags[0]
            check = tagged(facts.get(order[node]), node, cells[k], kind, a, b, rows[row][k][2])
            entries.append(dict(kind=kind, row=row, column=start + 1, **check))
    require(len({e["fact"] for e in entries}) == len({e["id"] for e in entries}) == 8
            and [e["context"] for e in entries[:4]] == [e["context"] for e in entries[4:]]
            and len({e["context"] for e in entries}) == 4, "Reused tag, identifier or reporting period")
    return dict(table=ordinal, grid=pin(rows), identity=pin(identity), facts=pin(terms), entries=entries), doc, terms


def compare(parsed, doc, terms, source, cells):
    require([c["kind"] for c in cells] == list(KINDS) and len({c["end"] for c in cells}) == 1
            and all(c["form"] == "10-Q" for c in cells), "Unmatched exhibit roles")
    end = cells[0]["end"]
    column = 4 if end == source["period"] else 10
    selected = {k: {"focus": select(terms, k, "10-Q", end)} for k in KINDS}
    previous = statement(doc, source, terms, selected, "focus")
    require(not previous["common"] and not previous["positions"]["diluted"], "Changed original literal test")
    details = {}
    for cell in cells:
        kind = cell["kind"]
        target = selected[kind]["focus"]
        position = [t for t in parsed["entries"] if t["kind"] == kind and t["column"] == column]
        require(len(position) == 1, "No unique quarterly EPS cell")
        t = position[0]
        require(t["start"] == target["start"] == end[:4] + "-04-01" and t["end"] == target["end"] == end
                and t["amount"] == cell["amount"] == token(target["signed"]) and target["state"] == "unique",
                "Signed EPS mismatch")
        if kind == "basic":
            require([parsed["table"], t["row"], t["fact"]] in previous["positions"][kind],
                    "Lost original basic position")
        details[kind] = [t["row"], t["fact"], t["amount"], target["selected"]]
    return dict(start=end[:4] + "-04-01", end=end, column=column, retained=previous, verified=details)
