"""Trace four changed Western Digital EPS cells across original statements and the dated revision note."""
from __future__ import annotations

import argparse
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import json
import re

from deepstock.data.store import DataStore
from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin, receipt
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_attachment_spacing import EVENTS, PILOT, SOURCE, SPACING, body, files, read, redacted, select
from scripts.report_sec_eps_comparisons import layout, shown
from scripts.report_sec_exhibit_history import fixed
from scripts.report_sec_exhibit_only import KINDS
from scripts.report_sec_primary_windows import locked
from scripts.report_sec_prior_metadata import LOCKS, require
from scripts.report_sec_prior_readings import statement_check
from scripts.report_sec_spacing_alignment import COMPARISON, EARLY


INDEX = 28
ENDS = ["2023-12-29", "2022-12-30"]
PRESS = "739fbab6fe649171f91793bb9f9e35254f1cf1e23b77679af30b3c8bb0e5c752"
RECENT = "6f4047045622c7c7a5e1145cf4563dce8bf05b6090e2ddc65f09e52a098546e2"
FIRST = "09086c6c1f718ed17ae9a44f0fb1089764413a0b894fe3333b034f6a53d401f5"
TABLES = {
    "opening": (6, "ad84b3430fef09a144f46de7254a270a75e398e43b0a84bd9c6ca0e67000ec07"),
    "new": (12, "995a9ffe6d4b78f6a93539237350a5ec4e21e321e8a5ebe0a9a62b1a787a6a33"),
    "old": (12, "519d83fc89c48fa62cf0de3e33def7790a4c0446d0754b6eea55b1244e3fb634"),
    "detail": (47, "6ac1e16fc51799a2edd7cf04fbae76af1f7aef58ab597724123cad1be8170bdc"),
    "previous": (49, "6d7fd6e95becdb3a88b7c4d85f3c38509830fd3439379d57883f8b3535b27798"),
    "revision": (50, "dc08b12a0e409e2e8cb2756352023d79240aa37f9c67cb24914c8eba560fdeaa"),
}


def tables(text):
    from lxml import etree

    root = etree.HTML(text.encode("utf-8"), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
    return list(root.iter("table"))


def grid(items, key):
    idx, expected = TABLES[key]
    data = []
    for row in items[idx].iter("tr"):
        line = []
        for cell in row:
            if cell.tag not in ("td", "th"):
                continue
            value = " ".join("".join(cell.itertext()).split())
            if value:
                require(shown(cell), "Invisible header or amount")
                line.append(value)
        data.append(line)
    require(pin(data) == expected, "Changed dates, positions or reported cells")
    if key == "revision":
        require(data[1] == ["Three Months Ended December 30, 2022"]
                and data[2][1:] == ["As Previously Reported", "Adjustment", "As Revised"], "Wrong revision")
    else:
        dates = ["December 29,2023", "December 30,2022"]
        if key in ("old", "previous"):
            dates = ["December 30,2022", "December 31,2021"]
        require(data[1] == ["Three Months Ended", "Six Months Ended"] and data[2] == dates * 2,
                "Unverified period order")
    return data


def number(v, *, eps=False, dash=False):
    if dash and v == "\u2014":
        return 0
    negative = v.startswith("(") and v.endswith(")")
    text = v[1:-1] if negative else v
    require(re.fullmatch(r"(?:0|[1-9][0-9]{0,2}(?:,[0-9]{3})*)" + (r"\.[0-9]{2}" if eps else ""), text),
            "Unclear sign, decimal or number")
    return int(text.replace(",", "").replace(".", "")) * (-1 if negative else 1)


def values(data, i, label, *, revision=False, eps=False, dash=False):
    row = data[i]
    require(row and row[0] == label, "Wrong line")
    cells = [v for v in row[1:] if v != "$"]
    require(len(cells) == (3 if revision else 4), "Wrong number of amount columns")
    result = [number(c, eps=eps, dash=dash) for c in cells]
    return result if revision else result[:2]


def reconcile(item):
    require(item["operating"] + item["other"] == item["pretax"]
            and item["pretax"] - item["tax"] == item["net"]
            and item["net"] - item["preferred"] == item["common"], "Unbalanced common loss")
    for kind in KINDS:
        shares = item["shares_" + kind]
        require(shares > 0 and (Decimal(item["common"] * 100) / shares).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP) == item[kind], "EPS inconsistent with printed precision")


def read_statement(data, *, original=False, opening=False):
    if original:
        rows = dict(operating=(11, "Operating income (loss)"), other=(16, "Total interest and other expense, net"),
                    pretax=(17, "Income (loss) before taxes"), tax=(18, "Income tax expense"),
                    net=(19, "Net income (loss)"), common=(19, "Net income (loss)"))
        first, weight = 22, 26
    else:
        rows = dict(operating=(12, "Operating loss"),
                    other=(17, "Interest and other expense:" if opening else "Total interest and other expense, net"),
                    pretax=(18, "Loss before taxes"), tax=(19, "Income tax expense"), net=(20, "Net loss"),
                    preferred=(22 if opening else 21, "Less: cumulative dividends allocated to preferred shareholders"),
                    common=(23, "Net loss attributable to common shareholders"))
        first, weight = 26, 30
    fields = {k: values(data, *args, dash=k == "preferred") for k, args in rows.items()}
    if original:
        fields["preferred"] = [0, 0]
    for j, kind in enumerate(("basic", "diluted")):
        fields[kind] = values(data, first + j, kind.title(), eps=True)
        fields["shares_" + kind] = values(data, weight + j, kind.title())
    results = [{k: v[i] for k, v in fields.items()} for i in range(1 if original else 2)]
    for row in results:
        reconcile(row)
    return results


def supporting(rows, note, *, earlier=False):
    for j, kind in enumerate(("basic", "diluted")):
        values_in_note = values(note, (10 if earlier else 15) + j, kind.title(), eps=True)
        label = "Basic and diluted" if earlier and j else kind.title()
        weights = values(note, (6 if earlier else 11) + 2 * j, label)
        for i, item in enumerate(rows):
            require(item[kind] == values_in_note[i] and item["shares_" + kind] == weights[i],
                    "Different EPS or shares in second table")


def adjustment(old, revised, note):
    changes = {}
    for key, i, label in (("other", 18, "Total interest and other expense, net"), ("pretax", 19, "Loss before taxes"),
                          ("tax", 20, "Income tax expense"), ("net", 21, "Net loss"),
                          ("basic", 24, "Basic"), ("diluted", 25, "Diluted")):
        first, change, last = values(note, i, label, revision=True, eps=key in KINDS)
        require(first == old[key] and last == revised[key] and first + change == last, "Revision does not reconcile")
        changes[key] = change
    return changes


def compare(opening, current, prior, evidence, cells):
    for kind in KINDS:
        selected = [v for v in cells if v["kind"] == kind]
        require(len(selected) == 2 and [v["end"] for v in selected] == ENDS
                and [v["column"] for v in selected] == [[4, 5], [10, 11]]
                and all(v["form"] == "10-Q" and v["table"] == 6 and v["row"] == (26 if kind == "basic" else 27)
                        for v in selected), "Wrong release positions")
        require([Decimal(v["signed"]) * 100 for v in selected] == [v[kind] for v in opening],
                "Wrong visible release amount")
        for label, expected, end in (("current", current[0], ENDS[0]), ("prior", prior, ENDS[1]),
                                     ("copy", current[1], ENDS[1])):
            term = evidence[kind][label]
            require(term["state"] == "unique" and term["end"] == end and Decimal(term["signed"]) * 100 == expected[kind],
                    "Table disagrees with inline quarter")
    require(prior == opening[1] and all(s["shares_" + k] == o["shares_" + k] for k in KINDS
            for s, o in zip(current, opening, strict=True)), "Earlier version or denominator changed")
    return [{k: b[k] - a[k] for k in a} for a, b in zip(opening, current, strict=True)]


def measure():
    first = locked(OUTPUT / "spacing-earlier", EARLY)
    after = locked(OUTPUT / "spacing-alignment", COMPARISON)
    mismatch, = [r for r in after["records"] if r["status"] == "different"]
    issue, = [r for r in first["records"] if r["i"] == INDEX]
    entry, = issue["comparisons"]
    release = list(select(SOURCE / EVENTS))[INDEX]
    require(mismatch["i"] == INDEX and entry["status"] == "verified" and mismatch["cik"] == issue["cik"]
            == int(release["cik"]) == 106040 and issue["accession"] == release["accession"]
            and issue["accession"] == "0000106040-24-000003", "Different issuer or status")
    _, links = files(PILOT, release["accession"])
    version = entry["version"]
    name, = [n for n, v in links.items() if v == version]
    raw, _, meta = body(PILOT, release, name, version)
    _, cells, _, _ = read(raw, version)
    study = locked(OUTPUT / "exhibit-spacing", SPACING)["records"][INDEX]
    require(pin(meta) == PRESS and study["documents"][version]["cells"] == redacted(cells)
            and len(cells) == 4, "Different original attachment")
    record = list(frozen())[INDEX]
    previous, = record["candidates"]
    current = record["current"]
    require(previous["cik"] == current["cik"] == issue["cik"] and [current["period"], previous["period"]] == ENDS
            and previous["form"] == current["form"] == "10-Q" and
            datetime.fromisoformat(previous["accepted"]) < datetime.fromisoformat(issue["acceptance"])
            < datetime.fromisoformat(current["accepted"]), "Wrong versions or event times")
    store = DataStore(OUTPUT)
    prior_html, old_ref = receipt(OUTPUT, store, previous)
    now_html, ref = receipt(OUTPUT, store, current)
    require(pin(ref) == RECENT and pin(old_ref) == FIRST, "Changed periodic document")
    for html, source, indices in ((prior_html, previous, [12, 49]), (now_html, current, [12, 47])):
        review = statement_check(html, source)
        require(review["identity"] == "single" and review["table"]["common"] == indices, "Different statement")
    _, _, statements = fixed(OUTPUT)
    eps = statements["events"][INDEX]
    opening_tables, later_tables, earlier_tables = [tables(t) for t in (raw, now_html, prior_html)]
    original = read_statement(grid(earlier_tables, "old"), original=True)
    opening = read_statement(grid(opening_tables, "opening"), opening=True)
    filed = read_statement(grid(later_tables, "new"))
    supporting(original, grid(earlier_tables, "previous"), earlier=True)
    supporting(filed, grid(later_tables, "detail"))
    changes = compare(opening, filed, original[0], eps, cells)
    revisions = adjustment(original[0], filed[1], grid(later_tables, "revision"))
    attached = [(i, result) for i, t in enumerate(later_tables) if (result := layout(t, eps))]
    require(len(attached) == 1 and attached[0][0] == 50 and
            all(q["exact_sum"] for q in attached[0][1]["rows"].values()), "No unique revision note")
    return dict(sources=[SPACING, EARLY, COMPARISON, PRESS, FIRST, RECENT], index=INDEX, original=pin(original),
                opening=pin(opening), periodic=pin(filed), ignored_six_month_columns=True, same_weights=True,
                changed=changes, revision=revisions, reference=attached[0][1], checks=pin(TABLES),
                outcomes_examined=False, **dict(LOCKS, current_periodic_inputs=True))


def report(*, save=False):
    data = measure()
    require(pin(data) == "719a521ac4b1ffee64c1b7dd14a9a0fa028e6e5ba1de2ac7a5fb9e242e238cb5",
            "Different reconciliation of the four EPS cells")
    return dict(proof=preserve(OUTPUT, "spacing-revision", data, save=save),
                index=INDEX, changes_in_cents=[{k: v[k] for k in KINDS} for v in data["changed"]],
                changes_in_millions=[{k: v[k] for k in ("other", "tax", "net", "common")} for v in data["changed"]],
                same_weights=data["same_weights"], exact_adjustments=len(data["revision"]),
                outcomes_examined=False, **dict(LOCKS, current_periodic_inputs=True))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
