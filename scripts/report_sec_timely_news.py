"""Measure the fixed issuer news coverage of eight retrospective clock intersections without estimating EPS."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts import report_sec_news_cutoff as news
from scripts import report_sec_observed_clocks as receipts
from scripts.capture_sec_periodic_pairs import BASE, pin
from scripts.report_sec_cutoff_margins import RESULT, packet
from scripts.report_sec_filing_day import PROOF, evidence
from scripts.report_sec_release_window import require
from scripts.report_sec_timely_reconciliation import EXCEPTIONS, SAFETY


COHORT = "0eccc2f610dc5e520f67dcf5869170e80f6214f5a8632f2f362852d2724443a5"
CASES = {
    65: ("2024-04-26", "spacing", 58815, 59280, 59340, 10800, 10800, "periodic"),
    95: ("2024-04-25", "timely", 8844, 10740, 10800, 8904, 8844, "sec"),
    120: ("2024-07-31", "original", 4397, 4440, 4500, 4249, 4249, "periodic"),
    121: ("2024-07-25", "timely", 6049, 5640, 5700, 5582, 5582, "periodic"),
    124: ("2024-08-06", "repeat", 6675, 6540, 6600, 6463, 6463, "periodic"),
    129: ("2024-07-31", "original", 58871, 59040, 59100, 10800, 10800, "periodic"),
    186: ("2024-11-27", "original", 58979, 59040, 59100, 10800, 10800, "periodic"),
    188: ("2024-11-01", "original", 57575, 57540, 57600, 8904, 8904, "periodic"),
}
FIELDS = ("requests", "nonempty", "articles")


def figures(entries):
    pre = [r for r in entries if r["early"]]
    issuer = [r for r in pre if r["issuer_only"]]
    amounts = [r for r in issuer if r["eps"] and r["amount"]]
    return dict(articles=len(entries), before=len(pre), issuer=len(issuer), lead=sum(r["lead"] for r in issuer),
                early_consensus=sum(r["consensus"] for r in pre),
                issuer_consensus=sum(r["consensus"] for r in issuer), eps_amount=len(amounts),
                all_markers=sum(r["consensus"] for r in amounts), direct=sum(r["direct"] for r in entries))


def aligned(i, mark, observed, start, later, articles):
    day, group, sec, first, last, periodic, margin, latest = CASES[i]
    require(i == observed["i"] == start["i"] == later["i"] and observed["accession"] == start["accession"]
            and later["initial"] == pin(start) and observed["joint"] and mark["joint"] and mark["timed"]
            and start["day"] == day and start["sec"] == [sec, sec] and start["release"] == [first, last]
            and later["periodic"] == [periodic, periodic] and later["joint"] == [margin, margin]
            and later["latest"] == latest and (group == "original") == observed["paired"] == mark["paired"],
            "Wrong source clock or original decision")
    require(len(articles) == len(observed["articles"]) and observed["requests"] and all(
            r["index"] == i and r["joint"] and r["timed"] and (not r["direct"] or
            not r["early"] and r["timing"] == "release_minute") for r in articles),
            "Different issuer, article coverage or original publication")
    require(all(r[2] == "later" for k in FIELDS for r in observed[k]), "Changed historical receipt evidence")
    return dict(i=i, tier=group, requests=len(observed["requests"]), **figures(articles))


def measure(root):
    initial = news.report(root)
    marks, rows = news.verified(root)
    seen = receipts.markets(root)
    first, later = packet(), evidence()
    require(initial["proof"] == news.REGISTER and pin(rows) == initial["masks"] and pin(marks) == initial["events"]
            and pin(receipts.count(seen, FIELDS)) == receipts.PROOFS["news"] and pin(first) == RESULT
            and pin(later) == PROOF and len(marks) == len(seen) == 200, "Changed retained source checks")
    checks = []
    for i, mark in enumerate(marks):
        articles = [r for r in rows if r["index"] == i]
        require(len(articles) == len(seen[i]["articles"]) and mark["joint"] == seen[i]["joint"]
                and mark["paired"] == seen[i]["paired"], "Different share-class aggregation")
        if i in CASES:
            checks.append(aligned(i, mark, seen[i], first["records"][i], later["records"][i], articles))
    require([r["i"] for r in checks] == list(CASES) and len({r[0] for r in CASES.values()}) == 7,
            "Wrong intersection set")
    selected = [r for r in rows if r["index"] in CASES]
    totals = figures(selected)
    require(all(sum(r[k] for r in checks) == v for k, v in totals.items()), "Unbalanced news totals")
    return dict(events=checks, totals=totals, distinct=len({r["fingerprint"] for r in selected}),
                requests=sum(r["requests"] for r in checks), timing=Counter(r["timing"] for r in selected),
                nonempty={k: sum(r[k] > 0 for r in checks) for k in totals}, sources=[COHORT, EXCEPTIONS, RESULT,
                PROOF, news.REGISTER, receipts.PROOFS["news"]], registry=pin(CASES), verified_consensus=False, **SAFETY)


def report(root):
    data = measure(root)
    return dict(proof=pin(data), **data)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=BASE / "resource-audit-20261225" / "news")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
