"""Test the five original circulation periods against a fixed two-decimal third display."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.report_cn_control_common_shares import PROOF as PRIOR_SPANS, ROOT as RANGES, STAGES, joint
from scripts.report_cn_control_publication_balance import PROOF as PUBLICATION, dated
from scripts.report_cn_monthly_document_dates import PROOF as CUTS
from scripts.report_cn_monthly_third_feed import (
    DATES, DEFAULT, PAPER, PRIOR, PROOF as THIRD, REGISTER, ROOT, SAFETY, SYMBOL, inputs, load, mark,
    observations, persist, pin, pinned_sessions, rates, require, rounded,
)


PROOF = "73a1dab6c4534a17458d0a3b3cabb478a49042e19b0bdc09a0bfa29aedd00d45"
DATES_USED = STAGES[:5]
EXCLUDED = "20140317"
ISSUER = SYMBOL[:6]
EXPECTED = ("", "prior", "nominal", "actual", "")


def predicted(quantity, interval, token):
    """Compare only endpoint predictions. A gap between them is inconclusive."""
    a, b = interval
    require(type(quantity) is int and quantity > 0 and 0 < a <= b, "Wrong quantity or share interval")
    lo, hi = (rounded(quantity*10000, k) for k in (b, a))
    left, right = token(lo), token(hi)
    if lo == hi:
        return "all" if left else "outside"
    if left or right:
        return "edge"
    return "outside" if hi-lo == 1 else "open"


def periods(groups):
    require(tuple(groups) == DATES_USED and [len(x) for x in groups.values()] == [41, 2, 44, 6, 1],
            "Changed positive session blocks")
    spans = {}
    for key, values in groups.items():
        balances = {v[2] for v in values.values()}
        require(len(balances) == 1, "Unstable circulation block")
        balance, = balances
        require(type(balance) is int and balance > 0, "Different circulation")
        spans["current/"+key] = (balance, balance)
        if key == DATES_USED[-1]:
            continue
        for source, precision, index in (("first", 4, 0), ("second", 6, 1)):
            for omit in (False, True) if key == DATES_USED[2] else (False,):
                sample = [v[index] for d, v in values.items() if not omit or d != EXCLUDED]
                require(len(sample) == len(values)-int(omit), "Wrong exclusion")
                for strict in (True, False):
                    suffix = ("/other" if omit else "")+("/strict" if strict else "/closed")
                    interval = joint(sample, precision, strict=strict)
                    require(interval is not None, "Changed common interval")
                    spans[source+"/"+key+suffix] = interval
    require(len(set(spans[k] for k in spans if k.startswith("current/"))) == 5, "Indistinct observed changes")
    return spans


def compare(day, quantity, entry, spans):
    def matches(x):
        return mark(ISSUER, day, "turnover", x) == entry["rate"]

    lots = rounded(quantity, 100)
    require(lots > 0 and mark(ISSUER, day, "lots", lots) == entry["lots"] and entry["rate"] is not None,
            "Wrong public display")
    return {name: {k: predicted(v, span, matches) for k, span in spans.items()}
            for name, v in (("shares", quantity), ("lots", lots*100))}


def links(cal):
    index, = [i for i, r in enumerate(cal["records"]) if (r["issuer"], r["day"]) == (SYMBOL, EXCLUDED)]
    hits = []
    for row in cal["months"]:
        for i, age, label in row["dated"]:
            if i != index:
                continue
            require(label == "unresolved" and row["issuer"] == SYMBOL and 0 <= age < 250
                    and not row["single"], "Changed exception window")
            hits.append(dict(age=age, normal=row["normal"], cutoff=row["cutoff"]))
    require(len({r["cutoff"] for r in hits}) == len(hits) == 12, "Lost cutoff")
    return hits


def inspect(base):
    rows = load(base / ROOT / "comparisons", THIRD)["records"][8:]
    public = load(base / ROOT / "checks", PAPER)["records"][ISSUER]
    notices = load(base / PRIOR / "publication-checks", PUBLICATION)["records"]
    earlier = load(base / PRIOR / "full-comparison", DATES)["records"][SYMBOL]
    verified = load(base / RANGES / "feasibility", PRIOR_SPANS)
    calendar = load(base / REGISTER / "by-cutoff", CUTS)
    held, extra = observations(base)
    secondary = held | extra
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    groups = {k: {} for k in DATES_USED}
    out = []
    require(len(rows) == 119 and len(public) == 94 and len(earlier) == len(notices) == 489,
            "Unexpected observation scope")
    for row, prior, notice in zip(rows, earlier[:len(rows)], notices[:len(rows)], strict=True):
        d = row["day"]
        key = max(k for k in DATES_USED if k <= d)
        require(d == prior["day"] == notice["day"] and row["code"] == SYMBOL and row["source"] == pin(prior),
                "Unmatched date")
        tag = dict(day=d, block=key, source=pin([row, notice]))
        if row["group"] == "other_day":
            require(row["supplied"] is False and d not in public and prior == notice, "Unexpected public row")
            out.append(dict(tag, absent=True))
            continue
        wanted = EXPECTED[DATES_USED.index(key)]
        values = inputs(d, read, secondary, symbol=SYMBOL)
        require(not row["missing"] and row["close"] and row["measured"] and notice["stage"] == dated(d)
                and notice["exact"] == ([wanted] if wanted else []) and rates(*values) == prior["readings"]["current"]
                and d not in groups[key], "Wrong prior chronology or quote")
        groups[key][d] = values
        out.append(dict(tag, absent=False, earlier=row["inclusive"]))
    for k in DATES_USED[:-1]:
        old = verified["segments"][k]
        require(old["days"] == len(groups[k]) and all(old[f][p]["consistent"]
                for f in ("first", "second") for p in ("strict", "inclusive")), "Different prior period")
    spans = periods(groups)
    for row in out:
        if row["absent"]:
            continue
        d = row["day"]
        qty = groups[row["block"]][d][0][0]
        row["matches"] = compare(d, qty, public[d], spans)
    return dict(host="server", inputs=[THIRD, PAPER, DATES, PUBLICATION, PRIOR_SPANS, CUTS], records=out,
                uses=links(calendar), **SAFETY)


def counts(data):
    out = {}
    for block in (*DATES_USED, EXCLUDED):
        selected = [r for r in data["records"] if block in (r["block"], r["day"])]
        rows = [r for r in selected if not r["absent"]]
        stats = dict(days=len(rows), absent=len(selected)-len(rows), previous=Counter(r["earlier"] for r in rows))
        for label in ("shares", "lots"):
            hits, edges = Counter(), Counter()
            for row in rows:
                for k, status in row["matches"][label].items():
                    if status == "all":
                        hits[k] += 1
                    elif status != "outside":
                        edges[k] += 1
            stats[label] = dict(hits=hits, uncertain=edges)
        out[block] = stats
    out["uses"] = {k: [sum(r["age"] < width and (k == "all" or r["normal"]) for r in data["uses"])
                        for width in (250, 20, 1)] for k in ("normal", "all")}
    return out


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed notice-date comparison")
    if save:
        persist(base / ROOT / "timing", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
