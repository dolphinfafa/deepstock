"""Read the original Massive news receipts against the 200 public clocks, without extracting estimates."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re

from scripts.capture_sec_periodic_pairs import BASE
from scripts.report_sec_filing_day import PROOF, evidence, pin
from scripts.report_sec_partner_coverage import (
    COVER, NEWS_HASH, Native, check_news_row, hash_json, mention, news, news_params, reviewed_release, verified_file,
)
from scripts.report_sec_release_window import comparison, observations, read_tables
from scripts.report_sec_source_pilot import (
    CLOCKS, GUIDANCE, LAG, LATE, MATCHES, WIRES, require, sessions, table,
)

REGISTER = "4b15330322e35c07eaebdc68fa4a0564b0f94400e0b3faa4a55fb2a0f225f222"
PER_SHARE = re.compile(r"\b(?:eps|earnings[\s-]+per[\s-]+share)\b", re.I)
MONEY = re.compile(r"\$\s*[+-]?(?:\d|\.\d)")


def timing(stamp, accepted, start):
    """The start of the release minute is a strict boundary, including the first second."""
    require(stamp.utcoffset() is not None and accepted.utcoffset() == timedelta(0)
            and LAG == timedelta(minutes=30), "Unverified zone or reading interval")
    before_sec = stamp < accepted
    if start is None:
        return dict(before_sec=before_sec, timing="unknown", early=False, lead=False, preceding_date=False)
    require(start.utcoffset() == timedelta(0) and not start.second and not start.microsecond,
            "Release must start on a whole UTC minute")
    earlier = min(start, accepted)
    early = stamp < earlier
    category = ("early" if early else "release_minute" if start <= stamp < start + timedelta(minutes=1)
                else "sec_first" if stamp < start else "after_release_minute")
    return dict(before_sec=before_sec, timing=category, early=early, lead=earlier - stamp >= LAG,
                preceding_date=stamp.astimezone(sessions.NEW_YORK).date() < earlier.astimezone(sessions.NEW_YORK).date())


def features(row, symbols):
    """Markers can occur in different sentences. There is no inference about the associated number."""
    tickers = row["tickers"]
    require(tickers and isinstance(tickers, list) and all(type(s) is str and s for s in tickers)
            and set(tickers).intersection(symbols), "No event ticker")
    fields = [(row.get(k) or "") for k in ("title", "description")]
    require(all(type(s) is str for s in fields), "Unrecognized text")
    return dict(consensus=mention(row), issuer_only=set(tickers) <= set(symbols),
                eps=any(PER_SHARE.search(v) for v in fields), amount=any(MONEY.search(v) for v in fields))


def verified(root):
    releases = table(WIRES, MATCHES)
    original = news(root, releases, table(CLOCKS, GUIDANCE | LATE))
    require(original["requests"] == 203 and original["events"] == 200 and original["unique_ids"] == 2061
            and original["event_article_pairs"] == 2222 and original["issuer_matches"] == 15
            and original["events_without_news"] == 39, "Changed provider sample")
    files = Native(root)
    keys = verified_file(root / "public-search.json", COVER)
    clocks, _ = observations()
    _, events = read_tables()
    calendar = evidence()
    require(pin(calendar) == PROOF and [k[0] for k in keys] == list(range(200)), "Changed public inputs")
    articles, marks = {}, []
    for (i, day, symbols), event, bound in zip(keys, events, calendar["records"], strict=True):
        require(i == int(event["index"]) == bound["i"] and event["accession"] == clocks[i]["accession"]
                and len(symbols) == len(set(symbols)), "Changed event or share classes")
        accepted = datetime.fromisoformat(event["results_accepted_utc"])
        clock = comparison(clocks[i], accepted, date.fromisoformat(event["session"]))
        start = datetime.fromisoformat(clock["begin"]) if clock["bounds"] else None
        joint = bound["joint"] is not None
        require(not joint or start, "Missing release clock")
        marks.append(dict(timed=bool(start), joint=joint, paired=bound["eps"], q=i // 50 + 1))
        for symbol in symbols:
            params = news_params(symbol, day)
            for row in files.read("/v2/reference/news", params, "records"):
                stamp = check_news_row(row, params).astimezone(timezone.utc)
                result = dict(index=i, fingerprint=hash_json(row), direct=reviewed_release(row, releases.get(i),
                              stamp.astimezone(sessions.NEW_YORK)), guidance=i in GUIDANCE, **marks[i],
                              **features(row, symbols), **timing(stamp, accepted, start))
                key = (i, row["id"])
                require(articles.setdefault(key, result) == result, "Different article across share classes")
    files.check(NEWS_HASH)
    rows = [articles[k] for k in sorted(articles)]
    legacy = [r for r in rows if r["consensus"] and r["guidance"]]
    for field, test in (("unknown", lambda r: not r["timed"]), ("earlier", lambda r: r["early"]),
                        ("same_or_later", lambda r: r["timed"] and not r["early"])):
        subset = [r for r in legacy if test(r)]
        require(len(subset) == original["consensus"]["pilot"][field]["articles"]
                and len({r["index"] for r in subset}) == original["consensus"]["pilot"][field]["events"],
                "Earlier guidance clocks changed")
    require(len(rows) == 2222 and {r["index"] for r in rows if r["direct"]} == MATCHES
            and all(not r["early"] and r["timing"] == "release_minute" for r in rows if r["direct"]),
            "Unreconciled release records")
    return marks, rows


def tally(rows):
    return dict(pairs=len(rows), distinct=len({x["fingerprint"] for x in rows}),
                events=len({x["index"] for x in rows}), joint=len({x["index"] for x in rows if x["joint"]}),
                paired=len({x["index"] for x in rows if x["paired"]}),
                guidance=len({x["index"] for x in rows if x["guidance"]}),
                quarters=[len({x["index"] for x in rows if x["q"] == i}) for i in range(1, 5)])


def counts(rows):
    samples = {"all": rows, "timed": [x for x in rows if x["timed"]],
               "before_sec": [x for x in rows if x["before_sec"]],
               "before_sec_only": [x for x in rows if x["timed"] and x["before_sec"] and not x["early"]]}
    for tag in ("early", "lead", "preceding_date"):
        sample = [r for r in rows if r[tag]]
        samples[tag] = sample
        samples[tag + "_eps_amount"] = [r for r in sample if r["eps"] and r["amount"]]
        sample = [r for r in sample if r["issuer_only"]]
        samples[tag + "_issuer"] = sample
        sample = [r for r in sample if r["eps"]]
        samples[tag + "_issuer_eps"] = sample
        samples[tag + "_issuer_eps_amount"] = [r for r in sample if r["amount"]]
    for flag in ("unknown", "release_minute", "sec_first", "after_release_minute"):
        samples[flag] = [r for r in rows if r["timing"] == flag]
    return {k: tally(v) for k, v in samples.items()}


def measure(root):
    marks, rows = verified(root)
    return dict(receipts=NEWS_HASH, joint=PROOF, masks=pin(rows), events=pin(marks),
                coverage=counts(rows), literal=counts([r for r in rows if r["consensus"]]),
                direct=tally([r for r in rows if r["direct"]]), historical_delivery_verified=False,
                verified_consensus=False, trials_run=0, strategy_input_approved=False, holdout_locked=True)


def report(root):
    data = measure(root)
    require(pin(data) == REGISTER, "Changed timing comparison")
    return dict(proof=REGISTER, **data)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=BASE / "resource-audit-20261225" / "news")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
