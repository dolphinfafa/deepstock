"""Check the March 2023 EPS printed in each intervening exhibit before the April 2024 event."""
from __future__ import annotations

import argparse
from decimal import Decimal
import json
import re

from scripts.capture_sec_intervening import AREA, BINDING, DAYS, LOCKS, ORIGINAL, SUPPLEMENT, locked, pin, require
from scripts.capture_sec_intervening_exhibits import RECEIPTS, capture_all, queue
from scripts.capture_sec_spacing_supplement import earlier, preserve
from scripts.report_sec_attachment_spacing import IndependentTable, confirm, first
from scripts.report_sec_exhibit_only import KINDS, token
from scripts.report_sec_spacing_revision import tables


GRIDS = {
    (0, 0): "771c9d655a686a015c71ffacfd22161e858592380cbd9c5e587f3f9c1eef72d7",
    (1, 0): "ef10249b4b61c975a2a2abd929d95687a5406c3cb63321ce376f6eb3d67b5ad1",
    (1, 10): "67f67a8cd2be0a331937e8536b1ad9ca77e5fe88d8e1d438367102790437763f",
    (2, 0): "ee1ecf28a2c5248320476b3f6a0e969ccc547f307acde314021c5b6cfcf40d58",
    (2, 10): "4810fc75787b89e9678f7666d840b9b2971f0b6463d5b713efa5bd7c0b4eecde",
    (3, 0): "3e92f3dfe4fa3b7a9a295449403854de60c8a95910858cbc38a8c76018ee9931",
    (3, 10): "c07862dd5b7c6bd2a565d918f47d4e62a18b6740805f5e86497eac4f1c757735",
}
DATE = "Mar 31, 2023"
REVISED = ["As Previously Reported", "Restatement Impacts", "As Restated"]


def verified(html, table, ordinal):
    direct = first.grid(table)
    require(direct, "Missing physical cells")
    if any(s is None for row in direct for _, _, s in row):
        status, rows, controls = confirm(html, table, ordinal, direct)
        require(status == "empty" and controls, "Nonempty hidden amount or changed markup")
        return rows
    reader = IndependentTable(ordinal)
    reader.feed(html)
    reader.close()
    require(reader.valid() and direct == reader.rows, "Different column widths or visible text")
    return direct


def contains(row, left, right, expected):
    return sum(a <= left and right <= b and v == expected for a, b, v in row) == 1


def amount_at(row, kind, left, right):
    require(row[0] == (0, 3, kind.title() + " EPS"), "Changed EPS row")
    cells = [(a, b, v) for a, b, v in row if v and a < right and b > left]
    if len(cells) == 1:
        a, b, display = cells[0]
        require((a, b) == (left, right - 1) and re.fullmatch(r"\$[0-9]+\.[0-9]{2}|\(\$[0-9]+\.[0-9]{2}\)", display),
                "Incomplete signed amount")
        value = display.replace("$", "")
    else:
        require(len(cells) == 2 and cells[0] == (left, left + 1, "$")
                and cells[1][:2] == (left + 1, right - 1)
                and re.fullmatch(r"[0-9]+\.[0-9]{2}|\([0-9]+\.[0-9]{2}\)", cells[1][-1]),
                "Different currency or column")
        value = cells[1][-1]
    return -Decimal(value[1:-1]) if value.startswith("(") else Decimal(value)


def opening(rows, offset, kind):
    matches = [(a, b) for a, b, v in rows[5] if v == DATE]
    left = 3 + 6 * offset
    require(matches == [(left, left + 3)] and contains(rows[4], left, left + 3, "Quarter Ended"),
            "Missing March quarter or mixed horizon")
    return amount_at(rows[51 + (kind == "diluted")], kind, left, left + 3)


def bridge(rows, kind, old, new):
    dates = [(a, b) for a, b, v in rows[6] if v == DATE]
    require(len(dates) == len(REVISED) and [v for _, _, v in rows[4] if v] == REVISED,
            "Unverified revision headings")
    results = []
    for (a, b), label in zip(dates, REVISED, strict=True):
        require(b == a + 3 and contains(rows[4], a, b, label) and contains(rows[5], a, b, "Quarter Ended"),
                "Unverified adjustment period or order")
        results.append(amount_at(rows[27 + (kind == "diluted")], kind, a, b))
    before, change, revised = results
    require(before + change == revised and token(before) == old and token(revised) == new,
            "The dated revision does not reconcile")
    return [token(before), token(change), token(revised)]


def measure():
    event, comparison, _ = earlier()
    orig = locked(SUPPLEMENT / "earlier", ORIGINAL)
    require(orig["event"] == pin(event) and orig["comparison"]["reasons"] == ["different"],
            "Wrong original difference")
    previous, later = orig["file"]["amounts"], comparison["values"]
    papers = capture_all()
    require(pin([v for _, v in papers]) == RECEIPTS, "Changed public originals")
    results = []
    for i, ((html, ref), target) in enumerate(zip(papers, queue(), strict=True)):
        require(ref["request"] == pin(target) and target["accepted"] < event["acceptance"], "Later paper")
        found = tables(html)
        views = {}
        for j in ([0] if i == 0 else [0, 10]):
            views[j] = verified(html, found[j], j)
            require(pin(views[j]) == GRIDS[i, j], "Different source table")
        record = {kind: token(opening(views[0], i, kind)) for kind in KINDS}
        corrections = {} if i == 0 else {kind: bridge(views[10], kind, previous[kind], later[kind]) for kind in KINDS}
        results.append(dict(source=ref, issued=target["accepted"], day=DAYS[i], readings=record,
                            matches_first=record == previous, matches_copy=record == later, changes=corrections))
    return dict(records=results, event=pin(event), sources=[ORIGINAL, BINDING, RECEIPTS],
                outcomes_examined=False, **LOCKS)


def report(*, save=False):
    data = measure()
    require(pin(data) == "f85a754bb6c2a6905bad5af979085d1022453cfa37ba800b1d3bbb06a538ac09", "Changed chronology")
    records = data["records"]
    return dict(proof=preserve(AREA, "adjustment", data, save=save),
                history=[[r["day"], r["matches_first"], r["matches_copy"], len(r["changes"])] for r in records],
                outcomes_examined=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
