"""Physical positions on the sixteen pre-identified missing exhibit durations. No periodic amounts."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
import json
import re

from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_attachment_spacing import confirm
from scripts.report_sec_exhibit_only import token
from scripts.report_sec_exhibit_pairs import IndependentTable
from scripts.report_sec_primary_windows import PRIMARY
from scripts.report_sec_timely_labels import (
    EVENTS, IDS, KINDS, LOCKS, OUTPUT, PILOT, SOURCE, body, describe, files, first, locked, pin, require, select,
)


LABELS = "86f1850bb292ecb29604476889d34bc59abc496d8c8de617a948b0c3069bd0a2"
FOCUS = {8: 54, 11: 1, 54: 5, 63: 7, 88: 31, 95: 0, 111: 4, 121: 7, 138: 16, 145: 0, 158: 3, 165: 3}
LINES = {11: (38, 39), 54: (37, 40), 95: (25, 28), 111: (49, 54), 121: (30, 34), 158: (12, 16), 165: (21, 22)}
DATE_HEADERS = {11: (1, 2), 54: (1, 2), 95: (1, 2), 111: (2, 3), 121: (1, 2), 158: (1, 2), 165: (1, 2)}
MONTHS = {key: j for j, key in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
GROUP = re.compile(r"three months ended(?: (march 31|june 30),)?", re.I)
EPS = re.compile(r"(?:[0-9]{0,3}\.[0-9]{2,4}|\([0-9]{0,3}\.[0-9]{2,4}\))")
LABEL = "Net income (loss) available to common stockholders"
TOTAL = "Net income available to common stockholders"


def project(rows, removed):
    result = []
    for n, row in enumerate(rows):
        used, hidden = [], 0
        for k, (a, b, text) in enumerate(row):
            if (n, k) in removed:
                require(not text and b > a, "Nonempty or invalid control")
                hidden += b - a
                continue
            require(a - hidden == (used[-1][1] if used else 0) and b > a, "Unexpected column span")
            used.append((a - hidden, b - hidden, text or ""))
        result.append(used)
    return result


def grids(raw, node, table):
    native = first.grid(node)
    reader = IndependentTable(table, empty_controls=True)
    reader.feed(raw)
    reader.close()
    if not native or not reader.valid():
        return None, sorted(reader.invalid) or ["invalid"]
    require(not reader.collapsed_rows, "Do not delete physical rows")
    if any(s is None for row in native for x, y, s in row):
        status, independent, changes = confirm(raw, node, table, native)
        require(status == "empty" and reader.rows == independent
                and reader.removed == {(n, j) for n, j, a, b in changes}, "Unsupported hidden contents")
    else:
        require(reader.rows == native and not reader.removed, "Different visible positions")
    a, b = project(native, reader.removed), project(reader.rows, reader.removed)
    require(a == b, "Different physical projections")
    detail = dict(original=pin(native), visible=pin(a), removed=len(reader.removed), controls=pin(sorted(reader.removed)))
    return [a, b], detail


def calendar(label, when):
    if when:
        require(re.fullmatch(r"20[12][0-9]", label), "Missing year")
        month, day = when.split()
        year = label
    else:
        code = label.replace(".", "").replace(",", "").split()
        require(len(code) == 3, "Missing full date")
        x, y, year = code
        month, day = (y, x) if x.isdigit() else (x, y)
        require(re.fullmatch(r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)", month, re.I)
                and re.fullmatch(r"[0-3]?[0-9]", day) and re.fullmatch(r"20[12][0-9]", year), "Invalid date")
    return date(int(year), MONTHS[month[:3].lower()], int(day))


def span(grid, header, years, instant):
    kinds = [(x, y, GROUP.fullmatch(label)) for x, y, label in grid[header] if GROUP.fullmatch(label)]
    require(len(kinds) == 1, "Missing unique quarterly header")
    low, high, marker = kinds[0]
    printed = []
    for a, b, value in grid[years]:
        if not value or b <= low or a >= high:
            continue
        require(low <= a < b <= high, "Date crosses reporting intervals")
        printed.append((calendar(value, marker[1]), a, b))
    require(len(printed) >= 2 and len(set(s for s, a, b in printed)) == len(printed)
            and all(s < instant for s, a, b in printed), "Repeated or future date")
    latest = max(printed)
    prior = [r for r in printed if 350 <= (latest[0] - r[0]).days <= 380]
    require(len(prior) == 1, "Absent or competing comparison")
    return latest, prior[0]


def label_check(i, grid, n, kind):
    cap = kind.capitalize()

    def starts(index, value, *, only=False):
        row = grid[index]
        require(row and row[0][0] == 0 and row[0][2] == value and
                (not only or not any(s for a, b, s in row[1:])), "Different earnings caption")

    if i == 11:
        starts(n, cap + " earnings per common share")
    elif i == 54:
        starts(n, cap + " loss per share")
    elif i == 95:
        starts(n-1, cap + " earnings per ordinary share", only=True)
        starts(n, "attributable to Allegion plc shareholders:")
    elif i == 111:
        starts(n-3, cap + " earnings (loss) per common share:", only=True)
        starts(n-2, "Income (loss) from continuing operations")
        starts(n-1, "Income (loss) from discontinued operations")
        starts(n, LABEL)
    elif i == 121:
        starts(n-1, cap + " income per share:", only=True)
        starts(n, "Net income per share attributable to CBRE Group, Inc.")
    elif i == 158:
        starts(n-2, cap + " earnings per common share", only=True)
        require(not any(s for a, b, s in grid[n-1]), "Intervening statement data")
        starts(n, TOTAL)
    elif i == 165:
        starts(20, "Net income per common and common equivalent shares:", only=True)
        starts(n, cap)
    else:
        require(False, "Unregistered earnings label")


def number(row, first_col, end_col):
    positions = [(j, x, y, s) for j, (x, y, s) in enumerate(row) if s and x < end_col and y > first_col]
    require(len(positions) == 2 and positions[0][3] == "$", "Require one dollar marker and one decimal")
    j, a, b, symbol = positions[0]
    k, x, y, printed = positions[1]
    require(a == first_col and j + 1 == k and b == x and x < y <= end_col and EPS.fullmatch(printed),
            "Displaced amount or split sign")
    before = next((s for _, _, s in reversed(row[:j]) if s), "")
    after = next((s for _, _, s in row[k+1:] if s), "")
    require(not before.endswith(("(", "-", "+", "\u2212", "\u2013", "\u2014")) and not after.startswith((")", "%")),
            "Sign outside the printed decimal")
    value = first.number(printed)
    exact = Decimal("-" + printed[1:-1] if printed.startswith("(") else printed)
    require(value is not None and Decimal(value).as_tuple() == exact.as_tuple()
            and not (exact.is_zero() and exact.is_signed()), "Changed precision or negative zero")
    return dict(cell=k, column=[x, y], amount=token(value), precision=-exact.as_tuple().exponent,
                negative=exact.is_signed())


def positions(i, grid, instant):
    require(i in LINES, "Wrong scope")
    dates = span(grid, *DATE_HEADERS[i], instant)
    cells = []
    for k, line in zip(KINDS, LINES[i], strict=True):
        label_check(i, grid, line, k)
    for day, a, b in dates:
        group = {k: dict(row=n, **number(grid[n], a, b)) for k, n in zip(KINDS, LINES[i], strict=True)}
        require(group["basic"]["column"] == group["diluted"]["column"], "Different dates for basic and diluted")
        if i == 54:
            require(all(c["negative"] for c in group.values()), "Loss label missing negative amount")
        cells.append(dict(end=day.isoformat(), group=group))
    return cells


def inspect(i, raw, ordinal, instant):
    from lxml import etree

    tree = etree.HTML(raw.encode("utf-8"), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
    node = list(tree.iter("table"))[ordinal]
    reads, proof = grids(raw, node, ordinal)
    if i in (8, 88):
        require(not reads and "hidden_element" in proof, "Changed hidden markup")
        return dict(status="hidden", evidence=proof)
    require(reads, "Unresolved original layout")
    data = reads[0]
    if i == 63:
        require(data[24][0][2].lower().startswith("basic and diluted net loss per common share"), "Unverified caption")
        return dict(status="combined", evidence=proof)
    if i == 145:
        require([(x, y, s) for x, y, s in data[1] if s]
                == [(6, 15, "Second Quarter"), (18, 27, "First Two Quarters")]
                and [s for x, y, s in data[2] if s] == ["2024", "2023", "2024", "2023"],
                "Different printed period")
        return dict(status="quarter_only", evidence=proof)
    if i == 138:
        require(any(s.startswith("USD:EUR") for x, y, s in data[19])
                and not any(s == "$" for row in data[21:23] for x, y, s in row)
                and [s for x, y, s in data[2] if x >= 15 and s] == ["2023", "2024"], "Wrong annual scope")
        return dict(status="currency", evidence=proof)
    left, right = [positions(i, grid, instant) for grid in reads]
    require(left == right, "Two physical readings must agree")
    return dict(status="paired", evidence=proof, readings=left)


def read(i, event, row, primary):
    accepted = datetime.fromisoformat(event["acceptance_at"])
    require(i in IDS and i == row["index"] == primary["i"] and row["previous"] == "original_absent"
            and event["accession"] == row["accession"] == primary["accession"]
            and int(event["cik"]) == int(primary["cik"]) and primary["single"], "Changed event or primary")
    main, names = files(PILOT, event["accession"])
    _, _, meta = body(PILOT, event, event["primary_document"], main)
    require(pin(meta) == primary["primary"] and len(names) == len(set(names.values()))
            and set(names.values()) == row["exhibits"].keys() == primary["links"].keys(), "Changed exhibits")
    tables = []
    result = {}
    for name, version in sorted(names.items()):
        raw, _, receipt = body(PILOT, event, name, version)
        doc = row["exhibits"][version]
        require(doc == describe(raw, True), "Different selected table or visible words")
        for entry, details in doc["candidates"].items():
            if not any("basic" in r["kinds"] for r in details["rows"]):
                continue
            table = int(entry)
            tables.append(table)
            if i == 158 and table == 65:
                from lxml import etree

                tree = etree.HTML(raw.encode("utf-8"), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
                require("Basic industry" in first.normalize(" ".join(list(tree.iter("table"))[table].itertext())),
                        "Unverified industry exposure")
                continue
            require(not result and FOCUS[i] == table and
                    {k for r in details["rows"] for k in r["kinds"]} == set(KINDS), "Other EPS table")
            measured = inspect(i, raw, table, accepted.date())
            link = primary["links"][version]
            visible = link["direct"] and link["visible"] and primary["item"] == [True, True]
            result = dict(version=version, table=table, file=pin(receipt), visible=visible, **measured)
    require((i in FOCUS) == bool(result) and (i in LINES) == (result.get("status") == "paired")
            and (i not in LINES or row["form"] == "10-Q"), "Different form, missing or conflicting positions")
    if not result:
        require(row["counts"]["visible"] == "diluted", "Different literal support")
        result = dict(status="no_basic")
    return dict(i=i, accession=row["accession"], cik=int(primary["cik"]), acceptance=accepted.isoformat(),
                form=row["form"], source=pin(row), primary=pin(primary), tables=tables, **result)


def measure(output):
    data = locked(output / "timely-labels", LABELS)
    roots = locked(output / "primary-issuers", PRIMARY)
    events = select(SOURCE / EVENTS)
    require(not data["periodic_inputs"] and not roots["periodic_inputs"] and not roots["exhibit_inputs"]
            and not data["outcomes_examined"] and not data["signed_cells_added"]
            and len(data["records"]) == len(roots["records"]) == len(events) == 200, "Unregistered sources")
    records = [read(i, events[i], data["records"][i], roots["records"][i]) for i in IDS]
    return dict(source=LABELS, primary=PRIMARY, records=records, **LOCKS)


def report(output=OUTPUT, *, save=False):
    result = measure(output)
    proof = preserve(output, "timely-layouts", result, save=save)
    records = result["records"]
    return dict(proof=proof, counts=Counter(r["status"] for r in records), events=len(records),
                paired=[r["i"] for r in records if r["status"] == "paired"],
                visible=[r["i"] for r in records if r["status"] == "paired" and r["visible"]], **LOCKS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(parser.parse_args())), sort_keys=True))
