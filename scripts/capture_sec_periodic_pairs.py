"""Capture primary SEC originals for the fixed development sample and its year-earlier pairs."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import uuid

from deepstock.data.sec_edgar import MAX_BODY_BYTES, SecClient, TokenBucket
from deepstock.data.store import DataStore, ROOT, digest, write_json
from deepstock.strategies.cn.auction.forward import _command_lock
from deepstock.strategies.us.sec_events import history, sessions
from deepstock.strategies.us.sec_events.fair_access import FairAccessClient
from scripts.build_sec_event_history import document_url, HISTORY_RATE
from scripts.report_sec_periodic_coverage import ARCHIVE_CHECKS, read_tables, verify_archive
from scripts.report_sec_source_pilot import canonical, require

BASE = ROOT / "artifacts/research"
SOURCE = BASE / "us_sec_event_history"
OUTPUT = BASE / "sec-pairs-20261226"
ENDPOINT = "filing-primary-document"
FORMS = {"10-K", "10-Q"}


def pin(data):
    return sha256(canonical(data)).hexdigest()


def submissions(root, issuers):
    """Only read original periodic metadata within the fixed filing-date interval."""
    file = root / "calibration.json"
    require(digest(file) == ARCHIVE_CHECKS[file.name], "Changed acceptance mode")
    mode = json.loads(file.read_bytes())["mode"]
    groups = {}
    for cik in sorted(issuers):
        data = json.loads((root / "submissions" / f"{cik}.json").read_bytes())
        require(int(data["cik"]) == cik, "Different issuer archive")
        reports = {}
        for row in data["rows"]:
            filed = row["filing_date"]
            if row["form"] not in FORMS or not "2022-01-01" <= filed <= "2024-12-31":
                continue
            key = row["accession"]
            require(int(row["cik"]) == cik and history.ACCESSION.fullmatch(key) and key not in reports,
                    "Invalid filing identity")
            stamp = history.bulk_acceptance_to_utc(row["acceptance_bulk"], mode)
            require(date.fromisoformat(row["report_date"]) < stamp.astimezone(sessions.NEW_YORK).date()
                    <= date.fromisoformat(filed), "Impossible period or filing date")
            reports[key] = dict(cik=cik, accession=key, form=row["form"], period=row["report_date"],
                                accepted=stamp.isoformat(), filed=filed,
                                url=document_url(cik, key, row["primary_document"]))
        groups[cik] = reports
    return groups


def earlier(current, filings):
    """Do not choose a closest date from multiple matches."""
    end = date.fromisoformat(current["period"])
    return sorted((r for r in filings if r["form"] == current["form"] and r["form"] in FORMS
                   and r["cik"] == current["cik"] and r["filed"] < current["filed"]
                   and datetime.fromisoformat(r["accepted"]) < datetime.fromisoformat(current["accepted"])
                   and 350 <= (end - date.fromisoformat(r["period"])).days <= 380),
                  key=lambda r: r["accession"])


def select_pairs(root=SOURCE, pilot=BASE / "sec-news-20261225"):
    periods, matches = read_tables()
    verify_archive(root, pilot, periods, matches)
    groups = submissions(root, {int(m["cik"]) for m in matches if m["matches"] == "1"})
    pairs = []
    for period, m in zip(periods, matches, strict=True):
        current, prior = None, []
        if m["matches"] == "1":
            rows = groups[int(m["cik"])]
            current = rows[m["report_accession"]]
            require([current[k] for k in ("period", "form", "accepted", "filed", "url")] ==
                    [period["period"], m["form"], m["accepted_utc"], m["filed"], m["source"]],
                    "Reconstructed filing mismatch")
            prior = earlier(current, rows.values())
        pairs.append(dict(index=int(m["index"]), session=m["session"], current=current, candidates=prior))
    return pairs, pin(groups)


def documents(pairs):
    docs = {}
    for pair in pairs:
        if pair["current"] is None:
            continue
        selected = [pair["current"]]
        if len(pair["candidates"]) == 1:
            selected.extend(pair["candidates"])
        for row in selected:
            url = row["url"]
            require(docs.setdefault(url, row) == row, "Inconsistent repeated filing")
    return dict(sorted(docs.items()))


def describe(pairs, universe):
    counts = Counter()
    for p in pairs:
        if p["current"] is None:
            counts["no_current"] += 1
        else:
            kind = ("zero", "one", "ambiguous")[min(len(p["candidates"]), 2)]
            counts[p["current"]["form"] + "_" + kind] += 1
    return dict(events=len(pairs), documents=len(documents(pairs)), counts=counts,
                submissions_sha256=universe, selection_sha256=pin(pairs))


SUBMISSIONS = "76c5cd195137a9b60aa8bd8686735be062ecaccd978c444725fbf3756baccee9"
SELECTION = "53965dc3bf30084fa3fff4875f0ad3b9de11d62728d38010aacfb7b1d5e50373"


def frozen():
    pairs, universe = select_pairs()
    require(universe == SUBMISSIONS and pin(pairs) == SELECTION, "Changed issuer, date, form or comparator")
    return pairs


def local_client(output, store):
    import deepstock.web.config  # noqa: F401 (loads the existing gate)

    def capture(provider, endpoint, value, market, restricted=False):
        require((provider, endpoint, market, restricted) == ("SEC", ENDPOINT, "US", False), "Wrong SEC contract")
        path = output / "responses" / (uuid.uuid4().hex + ".json")
        write_json(path, value)
        meta = dict(provider=provider, endpoint=endpoint, market=market, restricted=restricted,
                    origin="provider_response", retrieved_at_utc=datetime.now(timezone.utc).isoformat())
        return store.import_file(path, meta)["id"]

    raw = SecClient(limiter=TokenBucket(min(HISTORY_RATE, 2.0)), capture=capture, timeout=60)
    client = FairAccessClient(raw, SOURCE / "sec-cooldown.json")
    require(client.enabled()[0] and client.cooldown_until() is None, "SEC disabled or in cool-down")
    return client


def inspect_raw(url, data):
    require(data["url"] == url and data["http_status"] == 200, "SEC document unavailable or redirected")
    stamp = datetime.fromisoformat(data["observed_at"])
    require(stamp.tzinfo is not None, "Naive SEC observation")
    body = data["body"]
    size = len(body.encode("utf-8", "replace"))
    whole = (size < MAX_BODY_BYTES and re.search(r"<html\b", body[:25000], re.I)
             and re.search(r"</html\s*>", body[-2000:], re.I))
    require(whole and not re.search("undeclared automated tool|request rate threshold exceeded", body[:2000], re.I),
            "Incomplete SEC HTML or access page")
    return body


def verified(store, url, version):
    manifest = store.get(version)
    meta = manifest["contract"]
    require(manifest["id"] == version and manifest["provider"] == meta["provider"] == "SEC"
            and meta["endpoint"] == ENDPOINT and manifest["origin"] == meta["origin"] == "provider_response"
            and meta["market"] == "US" and manifest["status"] == "evidence", "Invalid periodic receipt")
    raw = json.loads(store.verified_path(manifest, "raw").read_bytes())
    body = inspect_raw(url, raw)
    ref = dict(version=version, raw_sha256=manifest["raw_sha256"], observed_at=raw["observed_at"],
               url=url, body_sha256=sha256(body.encode()).hexdigest())
    return body, ref


def receipt(output, store, row, client=None):
    url = row["url"]
    key = pin(row)
    path = output / "receipts" / (key + ".json")
    if path.exists():
        ref = json.loads(path.read_bytes())
        body, expected = verified(store, url, ref["version"])
        require(ref == expected, "Changed document receipt")
        return body, ref
    require(client is not None, "Missing periodic document in offline mode")
    require(shutil.disk_usage(output).free >= 12 * 2**30, "Insufficient free space")
    response = client.get(ENDPOINT, url)
    require(not response.redirects and response.url == url and response.http_status == 200,
            f"Unexpected primary document response, HTTP {response.http_status}")
    body, ref = verified(store, url, response.capture_version)
    require(body == response.body and datetime.fromisoformat(ref["observed_at"]) == response.observed_at,
            "Wrong captured response")
    write_json(path, ref)
    return body, ref


def manifest(refs):
    ids = {r["version"] for r in refs.values()}
    require(len(ids) == len(refs) == 364, "Missing or repeated capture")
    return dict(documents=len(refs), submissions=SUBMISSIONS, selection=SELECTION,
                receipts_sha256=pin(refs), first_observation=min(x["observed_at"] for x in refs.values()),
                last_observation=max(x["observed_at"] for x in refs.values()), strategy_input_approved=False)


def run(fetch=False):
    pairs = frozen()
    store = DataStore(OUTPUT)
    path = OUTPUT / "verified.json"
    with _command_lock(OUTPUT, "capture") as obtained:
        require(obtained, "Capture already active")
        client = local_client(OUTPUT, store) if fetch and not path.exists() else None
        refs = {}
        for n, (url, row) in enumerate(documents(pairs).items(), 1):
            _, refs[url] = receipt(OUTPUT, store, row, client)
            if client and (n == 1 or n % 25 == 0):
                print(json.dumps(dict(processed=n, **client.stats)), flush=True)
        saved = manifest(refs)
        if path.exists():
            require(saved == json.loads(path.read_bytes()), "Changed SEC pair archive")
        else:
            require(fetch, "Missing pinned archive")
            write_json(path, saved)
    return {**describe(pairs, SUBMISSIONS), **saved}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Allow gated retrieval of missing primary documents")
    print(json.dumps(run(parser.parse_args().fetch), sort_keys=True))
