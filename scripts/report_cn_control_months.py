"""Project four issuers' exact paired disagreements onto previously frozen C1 windows."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.cn_control_disclosure_inventory import EARLIER
from scripts.report_cn_control_daily import DEFAULT, PROOF as SERIES, ROOT, SAFETY, basis_check, load, persist, pin, require
from scripts.report_cn_monthly_control_dates import (
    AREA, CLOCKS, GRID, MATRIX, PREVIOUS, PROFILE, PROOF as PEERS, counters, grid, population, profiles, uses,
)
from scripts.report_cn_turnover_alignment import pairing


PROOF = "39393ffeb9a5b0a724626b7de888a60c60008fbee50c957f12b3c9f875923433"


def qualify(data, paired):
    prior = {(r["day"], r["code"]) for r in paired["controls"] if r["different"]}
    records = []
    for c, sequence in sorted(data["records"].items()):
        for row in sequence:
            if not row.get("different"):
                continue
            day = row["day"]
            require(row["close"] and row["quantity"] and not row["zero"] and
                    basis_check(row, "current", "first")
                    and row["held"] == ((day, c) in prior or (day, c) == ("20130715", "002357.SZ")),
                    "Changed dated question or first rate")
            records.append(dict(code=c, day=day, held=row["held"], peer=(day, c) in prior, evidence=pin(row),
                                matches=[k for k in row["readings"] if basis_check(row, k, "second")]))
    keys = {(r["day"], r["code"]) for r in records}
    require(len(keys) == len(records) and prior <= keys, "Duplicate day or dropped control")
    return records


def window(issuer, cutoff, indexes, positions, peers, original, earlier, quoted, normal, complete):
    hits = uses(indexes, issuer, cutoff, positions)
    if not hits:
        return None
    lookup = dict(indexes)
    retained = sorted((lookup[i]["day"], k) for i, k in hits if lookup[i]["peer"])
    prior = peers.get((issuer, cutoff))
    require(retained == (prior or []) and not (normal and not quoted), "Changed previous peer dates or labels")
    return dict(issuer=issuer, cutoff=cutoff, normal=normal, quoted=quoted, complete=complete, original=original,
                earlier=earlier, paired=bool(retained), window=hits)


def inspect(base):
    data = load(base / ROOT / "full-comparison", SERIES)
    paired = load(base / EARLIER / "control-dates", PEERS)
    records = qualify(data, paired)
    _, days = pairing(base)
    require(days == sorted(set(days)), "Repeated or reversed exchange day")
    positions = {d: i for i, d in enumerate(days)}
    peers = {(r["issuer"], r["cutoff"]): sorted((paired["controls"][i]["day"], k) for i, k in r["window"])
             for r in paired["months"]}
    prior = load(base / AREA / "field_uses", PREVIOUS)["records"]
    known = {(r["code"], r["cutoff"]): r for r in prior}
    entries = grid(base)["entries"]
    matrix, _ = profiles(base, entries)
    clocks = {k: counters(matrix, k)["with_objections"] for k in CLOCKS}
    normal = matrix["cutoff/normal_quoted"]
    require(len(entries) == 253720 and normal.sum() == 231696 and (clocks["cutoff_issuer"] & normal).sum() == 581
            and len(peers) == len(paired["months"]) == 23 and len(known) == len(prior), "Changed monthly grid")
    index = defaultdict(list)
    for i, row in enumerate(records):
        index[row["code"]].append((i, row))
    months = []
    for j, entry in enumerate(entries):
        issuer, cutoff = entry[:2]
        if issuer not in index:
            continue
        old = known.get((issuer, cutoff))
        flags = {k: bool(v[j]) for k, v in clocks.items()}
        require(flags == (old["clock"] if old else dict.fromkeys(CLOCKS, False)), "Different prior objection")
        item = window(issuer, cutoff, index[issuer], positions, peers, flags, bool(old and old["trace"]),
                      bool(matrix["cutoff/quoted"][j]), bool(normal[j]), bool(matrix["250/cutoff_issuer/with_positive"][j]))
        if item:
            months.append(item)
    require(len(months) == len({(r["issuer"], r["cutoff"]) for r in months})
            and {i for r in months for i, _ in r["window"]} == set(range(len(records)))
            and peers.keys() == {(r["issuer"], r["cutoff"]) for r in months if r["paired"]},
            "Duplicated or missing month, date or prior link")
    return dict(host="server", inputs=[SERIES, PEERS, PREVIOUS, GRID, MATRIX, PROFILE], records=records, months=months,
                **SAFETY)


def summarize(months, records):
    result = Counter(population(months))
    for r in months:
        new = not r["original"]["cutoff_issuer"] and not r["paired"]
        result["peer_month"] += r["paired"]
        result["additional"] += new
        for key, limit in (("long", 250), ("short", 20), ("today", 1)):
            relevant = [records[i] for i, k in r["window"] if k < limit]
            result["new_"+key] += new and bool(relevant)
            result["later_"+key] += any("after" in v["matches"] for v in relevant)
            result["extra_days_"+key] += sum(not v["held"] for v in relevant)
    return dict(result)


def counts(data):
    rows, dates = data["months"], data["records"]
    answer = {}
    for code in ["all", *sorted({r["code"] for r in dates})]:
        group = [r for r in rows if code == "all" or code == r["issuer"]]
        answer[code] = {key: summarize([r for r in group if key == "all" or r[key]], dates)
                        for key in ("all", "quoted", "normal")}
    return answer


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed control window results")
    if save:
        persist(base / ROOT / "disputed-months", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
