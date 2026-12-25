"""Offline record linkage for the frozen 2024 SEC development pilot. No API, credentials or returns."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from scripts.report_sec_source_pilot import (
    CHANGES, CLOCKS, COVER, FILING_SEARCH, GUIDANCE, ITEM_202, LATE, MARKERS, MATCHES, READING, WIRES,
    canonical, check_clock,
    phrase_hits, require, sessions, table,
)

NEWS_HASH = "12f473a66d7c49c1e0265be6f8e19644b7ff1d5f1923e37adcfb3a3ce065c204"
WIRE = "GlobeNewswire Inc."


def hash_json(value):
    return sha256(canonical(value)).hexdigest()


def verified_file(file, expected):
    b = file.read_bytes()
    require(sha256(b).hexdigest() == expected, "Changed public search keys")
    return json.loads(b)


class Native:
    """Verify the complete receipt, parameters and trimmed payload, including empty responses."""

    def __init__(self, base):
        self.folder = base / "native"
        self.pins = {}

    def read(self, path, params, field):
        name = hash_json([path, params]) + ".json.gz"
        require(name not in self.pins, "Duplicate query")
        raw = gzip.decompress((self.folder / name).read_bytes())
        self.pins[name] = sha256(raw).hexdigest()
        receipt = json.loads(raw)
        require(receipt["http"] == 200 and receipt["more"] is False
                and receipt["path"] == path and receipt["params"] == params, "Incomplete or wrong response")
        rows = receipt[field]
        require(isinstance(rows, list) and len(rows) <= params["limit"]
                and hash_json(rows) == receipt["sha256"], "Changed response data")
        return rows

    def check(self, expected):
        require(self.pins.keys() == {file.name for file in self.folder.glob("*.json.gz")}
                and hash_json(sorted(self.pins.items())) == expected, "Different receipt set")


def news_params(symbol, day):
    day = date.fromisoformat(day)
    require(day.year == 2024, "Only development news allowed")

    def midnight(ds):
        local = datetime.combine(ds, time.min, sessions.NEW_YORK)
        return local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    return {"ticker": symbol, "sort": "published_utc", "order": "asc", "limit": 1000,
            "published_utc.gte": midnight(day - timedelta(days=7)),
            "published_utc.lt": midnight(min(day + timedelta(days=2), date(2025, 1, 1)))}


def check_news_row(row, params):
    stamp = row["published_utc"]
    require(re.fullmatch(r"2024-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", stamp)
            and params["published_utc.gte"] <= stamp < params["published_utc.lt"]
            and row["id"] and params["ticker"] in row["tickers"], "Incorrect news linkage")
    require(type(row["insights"]) is bool, "Unexpected insight marker")
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(sessions.NEW_YORK)


def reviewed_release(row, event, stamp):
    """Only an exact URL from the issuer, period and content review qualifies."""
    if event is None or row["article_url"] != event["source"]:
        return False
    require(row["publisher"] == WIRE and urlsplit(row["article_url"]).hostname == "www.globenewswire.com"
            and stamp.strftime("%Y-%m-%d") == event["publication_day"]
            and stamp.strftime("%H:%M") == event["clock_et"], "Different issuer clock or publisher")
    return True



def mention(row):
    return bool(re.search(r"\bconsensus\b", (row.get("title") or "") + " " +
                          (row.get("description") or ""), re.I))


def before_release(stamp, clock):
    if not clock["clock_et"]:
        return None
    printed = datetime.fromisoformat(clock["publication_day"] + "T" + clock["clock_et"]).replace(
        tzinfo=sessions.NEW_YORK)
    return stamp < min(printed, datetime.fromisoformat(clock["acceptance_utc"]))


def news(base, releases, clocks):
    files = Native(base)
    keys = verified_file(base / "public-search.json", COVER)
    any_news, wires, matched = set(), set(), {}
    publishers, quarters, insights = Counter(), Counter(), Counter()
    identities, urls, seen = {}, set(), set()
    mentions, mentioned, split = set(), Counter(), defaultdict(set)
    for n, day, symbols in keys:
        for symbol in symbols:
            params = news_params(symbol, day)
            rows = files.read("/v2/reference/news", params, "records")
            require(rows == sorted(rows, key=lambda r: r["published_utc"]), "Unexpected ordering")
            for row in rows:
                stamp = check_news_row(row, params)
                rid = row["id"]
                fingerprint = hash_json(row)
                require(identities.setdefault(rid, fingerprint) == fingerprint, "Conflicting news identity")
                if (n, rid) in seen:
                    continue
                seen.add((n, rid))
                if mention(row):
                    mentioned[n] += 1
                    mentions.add(rid)
                    if n in GUIDANCE:
                        label = {True: "earlier", False: "same_or_later", None: "unknown"}[
                            before_release(stamp, clocks[n])]
                        split[label].add((n, rid))
                urls.add(row["article_url"])
                any_news.add(n)
                publishers[row["publisher"]] += 1
                q = n // 50 + 1
                quarters[q] += 1
                insights[q] += int(row["insights"])
                if row["publisher"] == WIRE:
                    wires.add(n)
                if reviewed_release(row, releases.get(n), stamp):
                    require(n not in matched and day == releases[n]["filed"], "Duplicate or misdated release")
                    matched[n] = check_clock(releases[n])
    files.check(NEWS_HASH)
    require(matched.keys() == releases.keys(), "Unconfirmed public release")

    def by_quarter(index):
        return [sum(n // 50 == q for n in index) for q in range(4)]

    return {"requests": len(files.pins), "events": len(keys), "event_article_pairs": len(seen),
            "unique_ids": len(identities), "unique_urls": len(urls), "publishers": dict(publishers),
            "events_with_news": len(any_news), "events_without_news": len(keys) - len(any_news),
            "events_with_wire": len(wires), "issuer_matches": len(matched),
            "articles_by_quarter": dict(quarters), "insight_markers_by_quarter": dict(insights),
            "events_by_quarter": by_quarter(any_news), "wire_events_by_quarter": by_quarter(wires),
            "matches_by_quarter": by_quarter(matched),
            "consensus": {"events": len(mentioned), "pairs": sum(mentioned.values()), "ids": len(mentions),
                          "pilot_coverage": len(mentioned.keys() & GUIDANCE),
                          "pilot": {k: {"articles": len(v), "events": len({n for n, _ in v})}
                                    for k, v in split.items()}},
            "session": dict(Counter(r["decision"] for r in matched.values())), "receipts_sha256": NEWS_HASH}


FILING_HASH = "518a5ac72d85820e8fb2ca07efb53379a958922acbf9bb0b5ae36860e4e28d4f"
RELAXED_ITEM = re.compile(r"\bitem\s*2\.02(?!\d)", re.I)


def filing_queries(records):
    """Regenerate one bounded request per endpoint and issuer from public dates."""
    by_issuer = defaultdict(list)
    for n, cik, accession, stamp in records:
        require(date.fromisoformat(stamp).year == 2024 and re.fullmatch(r"\d{10}-24-\d{6}", accession),
                "Outside development filings")
        by_issuer[cik].append((n, accession, stamp))
    for cik, parts in by_issuer.items():
        dates = [stamp for n, acc, stamp in parts]
        for endpoint in ("text", "disclosures"):
            params = {"cik": str(cik).zfill(10), "filing_date.gte": min(dates),
                      "filing_date.lt": (date.fromisoformat(max(dates)) + timedelta(days=1)).isoformat(),
                      "limit": 100 if endpoint == "text" else 1000}
            if endpoint == "text":
                params["form_type"] = "8-K"
            yield endpoint, "/stocks/filings/8-K/vX/" + endpoint, params, parts


def select_filings(rows, params, parts):
    """The response can span several filings. Only exact issuer, accession and day qualify."""
    pool = defaultdict(list)
    for r in rows:
        require(str(r["cik"]).zfill(10) == params["cik"]
                and params["filing_date.gte"] <= r["filing_date"] < params["filing_date.lt"],
                "Wrong issuer or outside requested dates")
        pool[r["accession_number"], r["filing_date"]].append(r)
    return {n: pool[acc, day] for n, acc, day in parts}


def filing_statistics(text, labels, markers, reading):
    require(markers.keys() == text.keys() == labels.keys(), "Incomplete filing comparison")
    main, tags, marker, pilot = Counter(), Counter(), Counter(), Counter()
    missing_heading = []
    quarter_counts = defaultdict(Counter)
    for n, record in markers.items():
        rows = text[n]
        require(len(rows) <= 1, "Multiple primary texts")
        if rows:
            require(rows[0].get("form_type") == "8-K", "Unexpected filing type")
        body = (rows[0].get("items_text") or "") if rows else ""
        main["accessions"] += bool(rows)
        main["nonempty"] += bool(body.strip())
        main["heading"] += bool(ITEM_202.search(body))
        relaxed_heading = bool(RELAXED_ITEM.search(body))
        main["heading_allow_joined_words"] += relaxed_heading
        if rows and not relaxed_heading:
            missing_heading.append(n)
        main["rule"] += bool(phrase_hits(body))
        if n in reading:
            main["pilot_rule"] += bool(phrase_hits(body))
        for field in ("item_heading", "primary_rule", "has_exhibit", "exhibit_rule"):
            marker[field] += int(record[field])
        rows = labels[n]
        tags["accessions"] += bool(rows)
        tags["label_rows"] += len(rows)
        tags["multiple"] += len(rows) > 1
        tags["financial_results"] += any(r.get("primary_category") == "financial_results" for r in rows)
        tags["earnings"] += any(r.get("secondary_category") == "earnings_and_performance" for r in rows)
        tags["quarterly"] += any(r.get("tertiary_category") == "quarterly_earnings" for r in rows)
        outlook = any(r.get("secondary_category") == "guidance_and_outlook" for r in rows)
        tags["outlook"] += outlook
        tags["outlook_and_exhibit_phrase"] += int(outlook and int(record["exhibit_rule"]))
        quarter = quarter_counts[1 + n // 50]
        quarter["events"] += 1
        quarter["any_label"] += bool(rows)
        quarter["outlook"] += outlook
        if n in reading:
            r = reading[n]
            require(record["accession"] == r["accession"], "Changed guidance sample")
            pilot["reviewed"] += 1
            pilot["exhibit_rule"] += bool(r["rule_hits"])
            pilot["any_label"] += bool(rows)
            pilot["outlook"] += outlook
            pilot["reading_change"] += r["label"] in CHANGES
            pilot["outlook_and_reading_change"] += outlook and r["label"] in CHANGES
            if outlook:
                pilot["outlook_with_reading_" + r["label"]] += 1
    return {"provider_primary": dict(main), "provider_labels": dict(tags),
            "text_without_item_heading": missing_heading, "labels_by_decision_quarter": dict(quarter_counts),
            "sec_markers": dict(marker), "guidance_subset": dict(pilot)}


def filings(base, markers, reading):
    files = Native(base)
    keys = verified_file(base / "reference.json", FILING_SEARCH)
    require(all(markers[n]["accession"] == acc for n, cik, acc, day in keys), "Wrong marker identifiers")
    selected = defaultdict(dict)
    fetched = Counter()
    for endpoint, path, params, parts in filing_queries(keys):
        rows = files.read(path, params, "results")
        fetched[endpoint] += len(rows)
        chosen = select_filings(rows, params, parts)
        require(not chosen.keys() & selected[endpoint].keys(), "Overlapping filing groups")
        selected[endpoint].update(chosen)
    files.check(FILING_HASH)
    stats = filing_statistics(selected["text"], selected["disclosures"], markers, reading)
    return dict(stats, requests=len(files.pins), fetched=dict(fetched), receipts_sha256=FILING_HASH)


def report(root):
    clocks = table(CLOCKS, GUIDANCE | LATE)
    wires = table(WIRES, MATCHES)
    reading = table(READING, GUIDANCE)
    markers = table(MARKERS, range(200))
    return {"news": news(root / "news", wires, clocks),
            "filings": filings(root / "filing-coverage", markers, reading),
            "historical_receipt_verified": False, "consensus_series_verified": False,
            "returns_evaluated": False, "holdout_locked": True, "trials_run": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Local source diagnostic folder")
    args = parser.parse_args()
    print(json.dumps(report(args.root), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
