"""Verify public issuer directory pages on the missing development dates. Command line is offline."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import gzip
import json
from pathlib import Path
import shutil

import httpx

from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_advanced_documents import refusal
from scripts.cn_prior_directory import fetch_page
from scripts.report_cn_issue_directory import API, LISTING, params, query
from scripts.report_cn_monthly_listing_names import (
    DEFAULT, GUARDS, PROOF as NAMES, ROOT, dates, persist, pin, require,
)


PROOF = "73ea560c76e384c3f65cb7735ff1da6b03df6f159af026cf4b06afb9993191d8"
SEARCH = "78ed3ac38d106b3e3cef951b099e6e7aec03c57a7db0470f346696fc672fdce2"
MAXIMUM = 768
STOPS = (1, 10, 151)
PERIODS = """2010-02-11 2010-02-18
2010-05-12 2010-05-12
2010-06-24 2010-06-30
2011-01-29 2011-01-29
2011-05-07 2011-05-07
2011-09-21 2011-09-29
2011-10-01 2011-10-05
2012-03-30 2012-04-03
2012-07-14 2012-07-17
2012-08-25 2012-08-29
2012-10-10 2012-10-11
2014-06-14 2014-06-29
2014-06-30 2014-07-03
2014-07-06 2014-07-21
2014-07-22 2014-08-06
2014-08-07 2014-08-08
2014-08-10 2014-08-25
2014-08-26 2014-09-10
2014-09-11 2014-09-12
2014-09-14 2014-09-29
2014-09-30 2014-10-15
2014-10-19 2014-11-03
2014-11-04 2014-11-11
2014-11-15 2014-11-30
2014-12-01 2014-12-11
2014-12-17 2014-12-31
2015-01-08 2015-01-13
2015-01-27 2015-01-29
2015-02-04 2015-02-19
2015-02-20 2015-03-03
2015-03-07 2015-03-22
2015-03-23 2015-03-26
2015-04-10 2015-04-25
2015-04-26 2015-04-28
2015-05-01 2015-05-16
2015-05-17 2015-06-01
2015-06-02 2015-06-12
2015-06-14 2015-06-29
2015-06-30 2015-07-01
2015-12-05 2015-12-17
2015-12-31 2016-01-06
2016-01-24 2016-02-08
2016-02-09 2016-02-18
2016-02-24 2016-03-10
2016-03-11 2016-03-26
2016-03-27 2016-04-11
2016-04-12 2016-04-27
2016-04-28 2016-05-13
2016-05-14 2016-05-29
2016-05-30 2016-06-14
2016-06-15 2016-06-23
2016-07-07 2016-07-12
2016-07-14 2016-07-29
2016-07-30 2016-08-14
2016-08-15 2016-08-20
2016-09-03 2016-09-18
2016-09-19 2016-10-04
2016-10-05 2016-10-20
2016-10-21 2016-11-05
2016-11-06 2016-11-21
2016-11-22 2016-12-07
2016-12-08 2016-12-23
2016-12-24 2016-12-29
2017-01-12 2017-01-27
2017-01-28 2017-02-12
2017-02-13 2017-02-28
2017-03-01 2017-03-16
2017-03-17 2017-03-18
2017-04-01 2017-04-16
2017-04-17 2017-05-02
2017-05-03 2017-05-18
2017-05-19 2017-06-03
2017-06-04 2017-06-19
2017-06-20 2017-07-05
2017-07-06 2017-07-21
2017-07-22 2017-08-06
2017-08-07 2017-08-22
2017-08-23 2017-09-07
2017-09-08 2017-09-23
2017-09-24 2017-10-09
2017-10-10 2017-10-25
2017-10-26 2017-11-10
2017-11-11 2017-11-26
2017-11-27 2017-12-12
2017-12-26 2018-01-10
2018-01-11 2018-01-26
2018-01-27 2018-02-11
2018-02-12 2018-02-27
2018-02-28 2018-03-02
2018-03-14 2018-03-29
2018-03-30 2018-04-14
2018-04-15 2018-04-30
2018-05-01 2018-05-16
2018-05-17 2018-06-01
2018-06-02 2018-06-17
2018-06-18 2018-07-03
2018-07-04 2018-07-19
2018-07-20 2018-08-04
2018-08-05 2018-08-06
2018-08-15 2018-08-30
2018-08-31 2018-09-15
2018-09-16 2018-09-26
2018-10-07 2018-10-22
2018-10-23 2018-10-26
2018-11-03 2018-11-18
2018-11-19 2018-12-04
2018-12-05 2018-12-05
2018-12-12 2018-12-26
2019-01-19 2019-02-01
2019-02-03 2019-02-18
2019-02-19 2019-03-06
2019-03-07 2019-03-22
2019-03-23 2019-04-07
2019-04-08 2019-04-23
2019-04-24 2019-05-09
2019-05-10 2019-05-23
2019-06-02 2019-06-17
2019-06-18 2019-07-03
2019-07-04 2019-07-19
2019-07-20 2019-08-04
2019-08-05 2019-08-09
2019-08-11 2019-08-26
2019-08-27 2019-09-11
2019-09-12 2019-09-17
2019-10-03 2019-10-18
2019-10-19 2019-11-03
2019-11-04 2019-11-11
2019-11-13 2019-11-28
2019-11-29 2019-12-14
2019-12-15 2019-12-30
2019-12-31 2020-01-15
2020-01-16 2020-01-16
2020-01-23 2020-02-07
2020-02-12 2020-02-27
2020-02-28 2020-03-14
2020-03-15 2020-03-23
2020-03-26 2020-04-10
2020-04-11 2020-04-26
2020-04-27 2020-05-12
2020-05-13 2020-05-26
2020-06-09 2020-06-24
2020-06-25 2020-07-10
2020-07-11 2020-07-26
2020-07-27 2020-08-11
2020-08-12 2020-08-27
2020-08-28 2020-09-12
2020-09-13 2020-09-28
2020-09-29 2020-10-14
2020-10-15 2020-10-30
2020-10-31 2020-11-15
2020-11-16 2020-11-28"""


def compact(days):
    results = []
    for d in sorted(days):
        value = date.fromisoformat(d)
        if results and (value - results[-1][1]).days == 1 and (value - results[-1][0]).days <= 15:
            results[-1][1] = value
        else:
            results.append([value, value])
    pairs = [[a.isoformat(), b.isoformat()] for a, b in results]
    require({d for a, b in pairs for d in dates(a, b)} == set(days), "Different public search days")
    return pairs


def missing(doc):
    require(pin(doc) == NAMES, "Unverified listing search windows")
    pending = {d for r in doc["records"] for d in r["missing"]}
    require(len(pending) == 1974 and not pending.intersection(doc["days"]), "Repeated listing search")
    return compact(pending)


def windows():
    pairs = [line.split() for line in PERIODS.splitlines()]
    days = [d for a, b in pairs for d in dates(a, b)]
    require(pin(pairs) == SEARCH and len(pairs) == 151 and len(set(days)) == len(days) == 1974
            and compact(days) == pairs, "Altered public query dates")
    return pairs


def check(root, args, client, n):
    key = pin(args)
    path = root / "directory" / (key+".json.gz")
    receipt = path.with_suffix("")
    ledger = root / "attempts" / (key+".json")
    if receipt.is_file():
        require(path.is_file() and ledger.is_file(), "Missing request receipt")
    else:
        require(client is not None and not path.exists() and not ledger.exists()
                and not (root / "refused.json").exists(), "Missing, rejected or incomplete issuer search")
        require(0 <= n < MAXIMUM and len(list(ledger.parent.glob("*.json"))) == n
                and shutil.disk_usage(root).free > 12 * 2**30 + 2**23, "Invalid page count or low disk reserve")
        ledger.parent.mkdir(exist_ok=True)
        with ledger.open("x", encoding="ascii") as out:
            json.dump(dict(order=n, query=key, start=datetime.now(timezone.utc).isoformat()), out)
    attempt = json.loads(ledger.read_bytes())
    require(attempt["query"] == key and attempt["order"] == n and n < MAXIMUM, "Unexpected issuer page order")
    source, digest = fetch_page(root, args, client)
    received = datetime.fromisoformat(json.loads(receipt.read_bytes())["received_at"])
    start = datetime.fromisoformat(attempt["start"])
    require(start.tzinfo and received.tzinfo and start <= received and source == path, "Unexpected capture clock")
    raw = gzip.decompress(path.read_bytes())
    require(0 < len(raw) <= 2**22, "Wrong directory size")
    return json.loads(raw), dict(page=key, sha256=digest, start=attempt["start"], received=received.isoformat())


def size(body, seen, prior):
    value = body["totalAnnouncement"]
    items = body.get("announcements") or []
    require(type(value) is int and 0 <= value <= 960 and (prior is None or prior == value)
            and type(items) is list and len(items) == min(30, value-seen), "Invalid issuer page or size")
    return value, len(items)


def read(base, stop=151, *, client=None, progress=False):
    require(stop in STOPS, "Unexpected search cutoff")
    root = base / ROOT / "issuer-search"
    pages, records, keys, validated = [], [], set(), {}
    prior = None
    for i, (first, last) in enumerate(windows()[:stop], 1):
        total, seen = None, 0
        for index in range(1, 33):
            args = params(LISTING, first, last, index)
            body, info = check(root, args, client, len(pages))
            start = datetime.fromisoformat(info["start"])
            require(prior is None or prior <= start, "Overlapping issuer requests")
            prior = datetime.fromisoformat(info["received"])
            pages.append(info)
            total, step = size(body, seen, total)
            seen += step
            if seen == total:
                break
        group = query(root, LISTING, first, last, validated)
        require(len(group) == total == seen and all((r[0], r[1]) not in keys for r in group),
                "Repeated or missing directory rows")
        keys.update((r[0], r[1]) for r in group)
        records.append(dict(first=first, last=last, pages=index, count=seen, source=pin(group)))
        if progress and (i <= 2 or i % 10 == 0 or i == stop):
            print("Intervals", i, "pages", len(pages), "titles", len(keys), flush=True)
    require({v["page"]: v["sha256"] for v in pages} == validated and len(pages) == len(validated),
            "Directory recheck failed")
    if stop == 151:
        targets = set(validated)
        require(targets == {f.stem for f in (root/"attempts").glob("*.json")}
                == {f.stem for f in (root/"directory").glob("*.json")}
                == {f.name[:-8] for f in (root/"directory").glob("*.json.gz")}, "Unaccounted request")
    return dict(inputs=[NAMES, SEARCH], host="quantitative", stop=stop, pages=pages, records=records, **GUARDS)


def collect(base, stop, *, progress=False):
    root = base / ROOT / "issuer-search"
    require(stop in STOPS and not (root / "refused.json").exists(), "Invalid or stopped issuer collection")
    root.mkdir(exist_ok=True, parents=True)
    with _command_lock(root, "issuer-search") as acquired:
        require(acquired, "Concurrent issuer search")
        def start(request):
            require(str(request.url) == API and request.method == "POST" and not (root / "refused.json").exists(),
                    "Wrong public directory or previous refusal")
        hooks = {"request": [start], "response": [lambda r: refusal(root, r)]}
        with httpx.Client(trust_env=False, follow_redirects=False, event_hooks=hooks) as client:
            return read(base, stop, client=client, progress=progress)


def counts(doc):
    group = doc["records"]
    return dict(intervals=len(group), pages=len(doc["pages"]), titles=sum(r["count"] for r in group),
                empty=sum(not r["count"] for r in group), sizes=Counter(r["pages"] for r in group))


def report(base=DEFAULT.parent, *, save=False):
    doc = read(base)
    require(pin(doc) == PROOF, "Unexpected issuer directory evidence")
    if save:
        require(persist(base / ROOT / "listing-directory", doc) == PROOF, "Unverified public directory listing")
    return dict(proof=PROOF, counts=counts(doc), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
