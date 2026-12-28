"""Compare all 46 one-minute profiles to the prior daily, five-minute and auction totals."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.capture_cn_turnover_intraday import sequence
from scripts.cn_monthly_closing_minutes import (
    BASE, DATES, ENTRIES, FILES, INDEX, PREVIOUS, PROOFS, REVISION, ROOT, SAFETY, STAMPS, pin, quantity, require,
)
from scripts.report_cn_dated_repairs import load
from scripts.report_cn_monthly_single_observation import PROOF as USES, ROOT as MONTHLY
from scripts.report_cn_turnover_auction import (
    AREA, AUCTION, DEST, OBSERVATIONS, STORE, auction, batches, complete, pairing, persist, primary, read_batch,
    selected, units,
)


PROOF = "6179b573310a89eb2072b169e1ac599f538c57067860f65a2d6773b098e7e01d"


def ledger(base):
    earlier = load(base / STORE / "review", PREVIOUS)
    earlier_rows = {(r["day"], r["code"]): r for r in earlier["records"]}
    single = load(base / MONTHLY / "single-date", USES)
    usage = {(r["day"], r["code"]): r for r in single["records"] if r["checks"]["category"] == "closing"}
    require(len(usage) == 18 and sum(len(r["links"]) for r in usage.values()) == 43 and
            all(pin(earlier_rows[k]) == r["checks"]["closing"] for k, r in usage.items()), "Different monthly links")
    pairs, days = pairing(base)
    chosen = selected(pairs)
    require(pin(sequence(chosen, False)) == DATES and len(earlier_rows) == 46, "Changed event sample")
    closing, stamp = auction(base)
    bars, metadata = read_batch(base / AREA / DEST, chosen)
    rows, calendar = primary(base, pairs)
    raw = {(r[0], r[2]): r for r in rows if (r[0], r[2]) in bars}
    second, _ = batches(base, pairs, days)
    require(not stamp["stopped"] and stamp["proof"] == AUCTION and pin(metadata) == OBSERVATIONS
            and calendar == days and closing.keys() == bars.keys() == set(ENTRIES) == raw.keys() == earlier_rows.keys(),
            "Changed registered bars")
    return earlier_rows, usage, closing, bars, raw, second


def match_prefix(row, quantity_hash, total, removed, previous):
    require(0 < removed < total, "Unexpected auction quantity")
    prior, final = quantity_hash(total-removed), quantity_hash(total)
    result = []
    for i, amount in enumerate(row["prefix"], 895):
        label = "remainder" if amount == prior else "total" if amount == final else None
        result.append(dict(time=i, match=label, both=previous[label]["both"] if label else None))
    return result


def measures(v, bars, one, two, call, earlier):
    symbol, d = v["symbol"], v["day"]
    require(v["grid"] == "complete" and v["rows"] == 241 and set(v["five"]) == set(STAMPS) and complete(bars)
            and v["prefix"][-1] == v["total"] and v["suffix"][-1] == v["single"][-1]
            and v["suffix"][0] == v["five"]["1500"] and len(v["prefix"]) == 6
            and len(v["single"]) == len(v["suffix"]) == 5, "Missing clock or inconsistent tail")
    require((d, symbol) == (earlier["day"], earlier["code"]) and
            two == sum(x[1] for x in bars.values()) and earlier["secondary_same"]
            and (one == two) == earlier["primary_same"], "Different previous daily check")

    def h(qty):
        return quantity(symbol, d, qty)

    require(call > 0 and call <= bars["1500"][1] and all((q != h(0)) == (t in v["positive"])
            for t, q in enumerate(v["single"], 896)), "Unverified closing tail")
    bad = [s for s in STAMPS if v["five"][s] != h(bars[s][1])]
    matches = {k: match_prefix(v, h, x, call, earlier[k]) for k, x in (("primary", one), ("secondary", two))}
    return dict(opening=v["opening"], same_first="0935" not in bad,
                first_without_open=v["without_auction"] == h(bars["0935"][1]),
                only_open=v["open_only"] == h(bars["0935"][1]), differences=bad,
                matching_five=48-len(bad), same_last="1500" not in bad, all_five=not bad,
                by_primary=v["total"] == h(one), by_secondary=v["total"] == h(two),
                same_daily=one == two, tail=v["positive"], single=[k for k, x in enumerate(v["single"], 896) if x == h(call)],
                final=v["total"] == v["prefix"][-1] and v["single"][-1] == h(call),
                after_1457=v["suffix"][2] == h(call), from_1457=v["suffix"][1] == h(call),
                after_1456=v["suffix"][1] == h(bars["1500"][1]),
                from_1456=v["suffix"][0] == h(bars["1500"][1]), **matches)


def inspect(base):
    packet = load(base / ROOT.name / "checks", PROOFS[2])
    require(packet["host"] == "quantitative" and packet["stage"] == 2
            and packet["inputs"] == [PREVIOUS, DATES, FILES, INDEX, REVISION]
            and [(r["day"], r["symbol"]) for r in packet["records"]] == list(ENTRIES), "Wrong transferred selection")
    history, activity, closing, bars, raw, second = ledger(base)
    records = []
    for packet_row in packet["records"]:
        key = packet_row["day"], packet_row["symbol"]
        earlier = history[key]
        require(earlier["side"] == raw[key][3] and key == (closing[key]["trade_date"], closing[key]["ts_code"]),
                "Changed issuer or side")
        one, two, call = raw[key][5], units(second[key][1], 1), units(closing[key]["vol"], 1)
        stats = measures(packet_row, bars[key], one, two, call, earlier)
        records.append(dict(symbol=key[1], day=key[0], side=earlier["side"], different=earlier["different"],
                            source=pin(packet_row), historic=pin(earlier), uses=len(activity.get(key, {}).get("links", [])),
                            **stats))
    return dict(host="server", inputs=[PREVIOUS, AUCTION, OBSERVATIONS, DATES, USES, PROOFS[2]], records=records, **SAFETY)


def profile(rows):
    flags = ("opening", "same_first", "first_without_open", "only_open", "matching_five", "same_last", "all_five",
             "by_primary", "by_secondary", "same_daily", "final", "after_1457", "from_1457", "after_1456", "from_1456")
    detail = {}
    for key in ("primary", "secondary"):
        daily = {}
        for i in range(6):
            points = [r[key][i] for r in rows]
            daily[str(895+i)] = dict(remainder=sum(v["match"] == "remainder" for v in points),
                                    total=sum(v["match"] == "total" for v in points),
                                    fits=sum(v["both"] is True for v in points),
                                    outside=sum(v["both"] is False for v in points),
                                    untested=sum(v["both"] is None for v in points))
        detail[key] = daily
    return dict(days=len(rows), uses=sum(r["uses"] for r in rows), differences=Counter(t for r in rows for t in r["differences"]),
                activity=Counter(t for r in rows for t in r["tail"]), single=Counter(t for r in rows for t in r["single"]),
                **{k: sum(r[k] for r in rows) for k in flags},
                uses_final=sum(r["uses"] for r in rows if r["final"]),
                uses_1457={k: sum(r["uses"] for r in rows if r[k][2]["both"]) for k in detail},
                uses_1500={k: sum(r["uses"] for r in rows if r[k][5]["both"]) for k in detail},
                readings=detail)


def counts(doc):
    rows = doc["records"]
    cases = [r for r in rows if r["side"] == "case"]
    groups = dict(all=rows, cases=cases, peers=[r for r in rows if r["side"] == "peer"],
                  singles=[r for r in rows if r["uses"]], different=[r for r in rows if not r["same_daily"]],
                  unusual=[r for r in rows if 898 in r["tail"]], residual=[r for r in cases if not r["secondary"][2]["both"]])
    for d in sorted(set(r["day"] for r in rows)):
        groups[d] = [r for r in cases if r["day"] == d]
    return {k: profile(v) for k, v in groups.items()}


def report(base=BASE, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Closing comparison changed")
    if save:
        persist(base / ROOT.name / "comparison", doc)
    return dict(proof=PROOF, counts=counts(doc), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
