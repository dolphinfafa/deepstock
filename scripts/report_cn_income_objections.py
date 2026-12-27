"""Reopen the two physical conflicts and all 34 vetoed C1 statement pairs without revising the register."""
from __future__ import annotations

import argparse
from collections import Counter
from itertools import accumulate
import json
from pathlib import Path
import re

from scripts.audit_cn_statement_timeline import persist
from scripts.cn_comparative_flow import SALES, coordinate, explicit, heading
from scripts.cn_prior_annual_fields import signed
from scripts.cn_unshared_income import (
    LABELS, LITERAL, READERS, bounds, candidates, caption, make_lines, positions, read, value,
)
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_unshared_income import (
    DEFAULT, EXTRA, LOCKS, POSITIONS, ROOT, SECTION, describe, load, locations, physical, pin, require, scope_rows,
)
from scripts.report_cn_unshared_pages import digest, load_text, population, resolve


SUBJECTS = (
    "finalpage/2011-03-16/59126099.PDF",
    "finalpage/2013-04-26/62428871.PDF",
    "finalpage/2013-08-09/62921295.PDF",
    "finalpage/2013-08-20/62962065.PDF",
    "finalpage/2013-08-22/62973013.PDF",
    "finalpage/2014-08-09/1200112600.PDF",
    "finalpage/2014-08-30/1200188795.PDF",
    "finalpage/2015-03-20/1200719680.PDF",
    "finalpage/2015-03-21/1200722953.PDF",
    "finalpage/2015-03-28/1200757451.PDF",
    "finalpage/2015-04-14/1200829234.PDF",
    "finalpage/2015-04-22/1200882099.PDF",
    "finalpage/2015-05-14/1201010304.PDF",
    "finalpage/2015-10-31/1201743749.PDF",
    "finalpage/2016-04-29/1202274444.PDF",
    "finalpage/2016-08-30/1202643800.PDF",
    "finalpage/2016-10-31/1202806544.PDF",
    "finalpage/2017-10-31/1204098289.PDF",
    "finalpage/2018-08-31/1205363078.PDF",
    "finalpage/2018-10-27/1205546298.PDF",
    "finalpage/2019-04-16/1206021783.PDF",
    "finalpage/2019-04-16/1206021832.PDF",
    "finalpage/2019-04-25/1206094323.PDF",
    "finalpage/2019-04-26/1206107863.PDF",
    "finalpage/2019-04-27/1206114526.PDF",
    "finalpage/2019-04-27/1206126323.PDF",
    "finalpage/2019-08-28/1206653666.PDF",
    "finalpage/2019-10-26/1207020203.PDF",
    "finalpage/2020-04-21/1207543136.PDF",
    "finalpage/2020-04-22/1207548708.PDF",
    "finalpage/2020-04-23/1207554703.PDF",
    "finalpage/2020-04-25/1207611421.PDF",
    "finalpage/2020-04-28/1207634812.PDF",
    "finalpage/2020-04-29/1207656178.PDF",
    "finalpage/2020-08-28/1208282836.PDF",
    "finalpage/2020-10-31/1208665347.PDF",
)
OBJECTIONS = "81215dbcbf92253b3414cae17b6844710e3547109c478954e6f291805251834c"
GRIDS = "3b9de479be8ff2b95a0cb3983555a31614fec4d77f344471e2cbf86e84678234"
POSITIONS_CHECK = "c33e44e787ecdbc5c4ab6a05c5d33a4d92be47da017e754b1381543fd07557bd"
OWNER = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
QUARTERS = tuple("\u7b2c" + s + "\u5b63\u5ea6" for s in "\u4e00\u4e8c\u4e09\u56db")
MONTHS = tuple("(" + s + "\u6708\u4efd)" for s in ("1-3", "4-6", "7-9", "10-12"))
OUTPUT = "allocation-controls"


def table_entries(points, period, engine):
    rows = make_lines(points, engine)
    start, = (i for i, r in enumerate(rows) if explicit(r["text"], engine))
    stop = next((j for j in range(start + 1, len(rows)) if heading(rows[j]["text"])), len(rows))
    sales = next(j for j in range(start + 1, min(start + 16, stop)) if SALES.search(rows[j]["text"]))
    head = caption(rows[start + 1:sales], period)
    require(isinstance(head, dict), "Unknown fiscal header")
    found = candidates(rows[sales:stop], head["width"])
    require(all(len(v) == 1 for v in found.values()), "Ambiguous income rows")
    entries = [found[k][0] for k in LABELS]
    require(positions(head, entries), "Misaligned income statement")
    nums = [r["amounts"] for r in entries]
    return entries, nums, [v - x - y for v, x, y in zip(*nums, strict=True)]


def residuals(points, period, status):
    a, b = [table_entries(points, period, e) for e in READERS]
    require(a[1:] == b[1:] and status in ("matched", "different_position", "attribution"),
            "Disagreement on allocation or wrong exception")
    dx = max(abs(x[0] - y[0]) for i, j in zip(a[0], b[0], strict=True)
             for x, y in zip(i["spans"], j["spans"], strict=True))
    dy = max(abs(i["y"] - j["y"]) for i, j in zip(a[0], b[0], strict=True))
    require((dx > 5 or dy > 7) == (status == "different_position")
            and any(a[2]) == (status == "attribution"), "Different original veto")
    return dict(verdict=status, page=[n["page"] for n in a[0]], x=round(dx, 2), y=round(dy, 2), diff=a[2]), a[1][1]


def native_totals(data, item, year):
    outcome = {}
    for e in READERS:
        q = []
        for page, line, *t in data[e]["quarters"]:
            nums = signed(item["pages"][e][page - 1].splitlines()[line - 1])
            require(len(nums) == 4 and [amount(v) for v in [*nums, *accumulate(nums)]] == t,
                    "Different original quarterly amount")
            q.append([page, year - sum(nums)])
        outcome[e] = q
    return outcome


def title(rows, year, page):
    hits = [i for i, row in enumerate(rows) if "\u7b2c\u4e00\u5b63\u5ea6" in row["text"] and "\u7b2c\u56db\u5b63\u5ea6" in row["text"]]
    require(len(hits) == 1 and 2 <= hits[0] <= len(rows) - 7, "Missing or multiple quarterly panels")
    at = hits[0]
    block = rows[at - 2:at + 7]
    name, unit, titles, ranges, rev, above, values, below, rest = block
    require(re.fullmatch(r"[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u53410-9\u3001.()]+" + year + "\u5e74\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6570\u636e", name["text"])
            and unit["text"] == "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01" and all(v["page"] == page for v in block)
            and above["text"] + below["text"] == OWNER and rest["text"].startswith("\u5f52\u5c5e\u4e8e")
            and all(block[i]["y"] > block[i + 1]["y"] for i in range(len(block) - 1)), "Wrong labels or units")
    first, second = bounds([titles], QUARTERS), bounds([ranges], MONTHS)
    require(first and second, "Wrong quarter sequence or duration")
    left = max(x for r in [above, below] for x, token in r["runs"])
    return block, dict(left=left, positions=first), dict(spans=second, left=left)


def monetary(a, b, label):
    """For each token from the text engine, locate its first character in the independent physical row."""
    require(a["text"] == b["text"] and a["page"] == b["page"] and abs(a["y"] - b["y"]) <= 7
            and all(len(t) == 1 for x, t in a["runs"])
            and all("".join(t for x, t in row["runs"]) == row["text"] for row in (a, b)),
            "Incompatible row or text")
    glyphs = a["runs"]
    measured = value(a, 4)
    require(measured and measured["label"] == label and all(glyphs[i][0] < glyphs[i + 1][0]
            for i in range(len(glyphs) - 1)), "Missing monetary glyphs")
    starts = [m.start() for m in LITERAL.finditer(a["text"])]
    observed, advance, last = [], 0, -1
    for x, token in b["runs"]:
        require(token and x > last and not any(advance < k < advance + len(token) for k in starts)
                and abs(x - glyphs[advance][0]) <= 5, "Crossed cell or missing position")
        if advance in starts:
            observed.append(advance)
        advance += len(token)
        last = x
    require(observed == starts and advance == len(glyphs), "Missing start of cell")
    return measured


def quarterly(points, period, page):
    require(period.endswith("1231") and sorted(points) == [page - 1, page], "Wrong quarter location")
    a, b = [title(make_lines(points, e), period[:4], page) for e in READERS]
    sales = monetary(a[0][4], b[0][4], "\u8425\u4e1a\u6536\u5165")
    owner = monetary(a[0][6], b[0][6], "")
    require(all(positions(r[1], [r[2], sales, owner]) for r in (a, b)), "Crossed quarter columns")
    amounts = owner["amounts"]
    return dict(page=page, grid=pin(points), evidence=[pin(a), pin(b)],
                values=[amount(i) for i in (*amounts, *accumulate(amounts))])


def compare(result, data, actual, native):
    prior = [r for k in READERS for r in data[k]["quarters"]]
    require(prior and all(pg == result["page"] and hashes == result["values"] for pg, ln, *hashes in prior)
            and len(result["values"]) == 8, "Original quarter row or accumulated total differs")
    differences = {v for e in READERS for pg, v in native[e]}
    require(len(differences) == 1, "Conflicting quarter totals")
    delta, = differences
    require(amount(actual - delta) == result["values"][-1], "Changed quarter difference")
    return dict(result, original_readers=sum(bool(v) for v in native.values()), delta_fen=delta)


def report(base, folder, cache, *, save=False):
    group = "additional"
    key, proof, count, pages = POSITIONS[group]
    stores = locations(base, group)
    chosen = dict(scope_rows(base, group, key))
    native = population(base, group)[1]
    inventory = load(base / ROOT / SECTION, proof)["records"]
    register = load(base / ROOT / EXTRA, POSITIONS_CHECK)["records"]
    require(len(set(SUBJECTS)) == len(SUBJECTS) == 36 and len(chosen) == len(inventory) == len(register) == count,
            "Changed fixed position set")
    records, controls, sources = {}, {}, {}
    for path in SUBJECTS:
        rec = chosen[path]
        points = physical(path, rec, stores, folder)
        data = native[path]
        period = rec["period"]
        require(describe(rec, points) == inventory[path] and pin(data) == rec["original"] and not rec["legacy"],
                "Different original")
        table = read(points, period)
        require(dict(original=rec["original"], period=period, pages=len(points), source=rec["source"],
                     positions=pin(inventory[path]), **table) == register[path], "Different income positions")
        out, pair = residuals(points, period, table["status"])
        records[path] = out
        if not period.endswith("1231") or not any(data[e]["quarters"] for e in READERS):
            continue
        text = load_text(path, data, cache, stores, rec["legacy"])
        out["q"] = native_totals(data, text, pair[0])
        page, = {t[0] for e in READERS for t in data[e]["quarters"]}
        file, sha = resolve(path, stores)
        require(sha == digest(file) == rec["source"] and page >= 2, "Different quarter source")
        panels = {k: coordinate(file, sha, k, folder) for k in [page - 1, page]}
        require(digest(file) == sha, "Changed filing during check")
        sources[path] = [page, pin(panels)]
        grid = quarterly(panels, period, page)
        controls[path] = compare(grid, data, pair[0], out["q"])
    require(pin(records) == OBJECTIONS and pin(sources) == GRIDS and len(controls) == 8,
            "Different objection population or quarter panels")
    packet = dict(income=POSITIONS_CHECK, original=OBJECTIONS, pages=GRIDS, records=records, controls=controls,
                  provider_values_used=False, changed=0, **LOCKS)
    result = pin(packet)
    if save:
        require(persist(base / ROOT / OUTPUT, packet) == result and load(base / ROOT / OUTPUT, result) == packet,
                "Changed control record")
    return dict(proof=result, status=Counter(v["verdict"] for v in records.values()),
                quarter_differences=Counter(v["delta_fen"] for v in controls.values()),
                original_readers=Counter(v["original_readers"] for v in controls.values()),
                provider_values_used=False, changed=0, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--folder", type=Path, required=True)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
