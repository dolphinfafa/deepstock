"""Explain three different vetoes in the seven later SEC exhibit matches. No change to prior decisions."""
from __future__ import annotations

import argparse
from datetime import date, datetime
from decimal import Decimal
import json

from deepstock.data.store import DataStore
from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin, receipt
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_eps_comparisons import ancestor, body, evidence, printed, shown, statement
from scripts.report_sec_exhibit_history import fixed, within_year
from scripts.report_sec_exhibit_only import token
from scripts.report_sec_incomplete_alignment import SAFETY
from scripts.report_sec_periodic_sections import structural
from scripts.report_sec_primary_windows import locked
from scripts.report_sec_timely_layouts import KINDS, first, grids, label_check, number, require, span
from scripts.report_sec_timely_publication import ALIGN, LAYOUTS


PUBLICATION = "f267a100e7a5e3bd4a6f5a6d39e81d09d425a45d9650541cd1dd2f91d9b86929"
ROLES = ("prior", "current", "copy")
LONG = "first quarter of fiscal 2024 included 14 weeks of operations and the first quarter of fiscal 2023 included 13 weeks"


def period(record, role):
    cells = [record[k][role] for k in KINDS]
    dates = {(r["start"], r["end"]) for r in cells}
    require(len(dates) == 1 and all(r["state"] == "unique" for r in cells), "Changed quarterly bounds")
    a, b = dates.pop()
    count = (date.fromisoformat(b) - date.fromisoformat(a)).days + 1
    return [a, b, count]


def duration(record, commentary):
    spans = [period(record, r) for r in ROLES]
    require(spans[1] == ["2023-10-29", "2024-02-03", 98] and spans[0] == spans[2]
            == ["2022-10-30", "2023-01-28", 91] and commentary.count(LONG) == 1
            and within_year("10-Q", record, "current", spans[1][1]) is None
            and all(within_year("10-Q", record, r, spans[0][1]) == spans[0][0] for r in ("prior", "copy")),
            "Different long quarter, disclosure or original veto")
    return dict(periods=spans, disclosure=pin(LONG), regular=False)


def locate_fact(doc, table, native, grid, row, group, kind, expected, terms):
    """Trace a visible number to the original physical cell and exactly one reported, signed XBRL fact."""
    a, b = group
    label_check(111, grid, row, kind)
    pos = number(grid[row], a, b)
    tr = list(table.iter("tr"))[row]
    items = tr.xpath("./td|./th")
    visible = [j for j, (_, _, value) in enumerate(native[row]) if value is not None]
    require(len(items) == len(native[row]) and len(grid[row]) == len(visible), "Changed statement grid")
    index = visible[pos["cell"]]
    cell = items[index]
    tags = list(cell.iter("ix:nonfraction"))
    facts = [f for f in terms if f["concept"] == kind and f["state"] == "parsed"
             and (f["start"], f["end"]) == (expected["start"], expected["end"])]
    require(len(tags) == len(facts) == expected["selected"] == 1, "Uncertain signed position")
    node, fact = tags[0], facts[0]
    require(list(doc.iter("ix:nonfraction"))[fact["i"] - 1] == node and shown(node)
            and ancestor(node, "table") == table and ancestor(node, "td") == cell
            and node.get("name").split(":")[-1].lower() == "earningspershare" + kind
            and all(node.get(attr) == fact[key] for attr, key in
                    (("id", "id"), ("contextref", "context"), ("unitref", "unit")))
            and printed(body(cell)) == Decimal(expected["signed"]) and pos["amount"] == token(expected["signed"]),
            "Different concept, period or printed value")
    return dict(row=row, index=index, fact=fact["i"], **pos)


def blocks(raw, doc, original, eps, roles, terms):
    table = list(doc.iter("table"))[11]
    native = first.grid(table)
    pair, control = grids(raw, table, 11)
    previous = roles == ("prior",)
    require(pair and (previous or roles == ("current", "copy")), "Wrong statement version")
    header = 1 if previous else 2
    start = 44 if previous else 49
    groups = {}
    for grid in pair:
        dates = span(grid, header, header + 1, datetime.fromisoformat(original["accepted"]).date())
        require(dates[0][0].isoformat() == original["period"], "Changed statement date")
        for role in roles:
            a, b, days = period(eps, role)
            day, x, y = dates[int(role == "copy")]
            require(b == day.isoformat() and b.endswith("-06-30") and a.endswith("-04-01") and days == 91,
                    "Different quarter or year")
            row = {k: locate_fact(doc, table, native, grid, start + 5 * j, (x, y), k, eps[k][role], terms)
                   for j, k in enumerate(KINDS)}
            require(groups.setdefault(role, row) == row, "Physical parsers disagree")
    return dict(layout=control, positions=groups)


def revision(observed, item):
    check, = observed["links"]
    require(check["category"] == "revision" and check["table"] == 56 and set(check["rows"]) == set(KINDS)
            and all(row["exact_sum"] for row in check["rows"].values()) and observed["wording"]["prior_revision"]
            and not observed["opposite"], "Unresolved revision")
    changes = {k: Decimal(item[k]["copy"]["signed"]) - Decimal(item[k]["prior"]["signed"]) for k in KINDS}
    require(set(changes.values()) == {Decimal("0.03")}, "Different prior-year revision")
    return dict(link=check, documents=observed["documents"], differences={k: token(str(v)) for k, v in changes.items()})


def read(store, output, pair, eps, terms):
    from lxml import etree

    i = pair["index"]
    if i == 165:
        return revision(evidence(store, output, pair, eps, terms), eps)
    result = {}
    for original, roles in [(pair["candidates"][0], ("prior",)), (pair["current"], ("current", "copy"))]:
        raw, meta = receipt(output, store, original)
        doc = etree.HTML(raw.encode(), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
        data = terms[original["url"]]
        standard = {k: statement(doc, original, data, eps, k) for k in roles}
        row = dict(document=meta["body_sha256"], initial=standard)
        if i == 11:
            require(all(set(t["common"]) == {13, 21} for t in standard.values()), "Missing common statement")
            if "current" in roles:
                row["long"] = duration(eps, structural(raw)["text"])
        else:
            require(i == 111 and not any(t["common"] for t in standard.values()), "Unexpected initial agreement")
            row["supplement"] = blocks(raw, doc, original, eps, roles, data)
        result[roles[0]] = row
    return result


def measure(output):
    previous = locked(output / "timely-publication", PUBLICATION)
    alignment = locked(output / "timely-alignment", ALIGN)
    filings = locked(output / "timely-layouts", LAYOUTS)
    store, pairs = DataStore(output), frozen()
    _, _, statements = fixed(output)
    records = []
    for public, match in zip(previous["records"], alignment["records"], strict=True):
        if not public["signed"] or public["both"]:
            continue
        i = public["i"]
        eps, pair = statements["events"][i], pairs[i]
        exhibit, = [r for r in filings["records"] if r["i"] == i]
        require(public["original"] == pin(match) and match["i"] == eps["index"] == pair["index"] == i
                and public["clocks"]["joint"] and public["joint"] is None
                and match["accession"] == exhibit["accession"] and eps["all_single"]
                and len(pair["candidates"]) == 1 and exhibit["form"] == eps["form"] == "10-Q",
                "Different clock or exception")
        for role, j in (("current", 0), ("prior", 1), ("copy", 1)):
            printed_row = exhibit["readings"][j]
            same = i != 165 or role != "prior"
            require(period(eps, role)[1] == printed_row["end"] and all(
                    (token(eps[k][role]["signed"]) == printed_row["group"][k]["amount"]) == same
                    and match["values"][role][k] == ("same" if same else "different") for k in KINDS),
                    "Changed public amount, duration or revision")
        facts = read(store, output, pair, eps, statements["terms"])
        records.append(dict(i=i, veto=pin(public), facts=facts))
    require([r["i"] for r in records] == [11, 111, 165], "Missing original failure")
    return dict(records=records, sources=[PUBLICATION, ALIGN, LAYOUTS], added=0, **SAFETY)


def report(output=OUTPUT, *, save=False):
    data = measure(output)
    return dict(proof=preserve(output, "timely-exceptions", data, save=save),
                explanations=[r["i"] for r in data["records"]], added=0, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
