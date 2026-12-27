"""Verify complete prior single-issuer CNINFO pages in an isolated collection archive."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

import httpx

from scripts.capture_cn_advanced_documents import _command_lock, refusal, write_json
from scripts.cn_listing_directory import API, params, publication, read_page
from scripts.report_cn_other_readings import DEFAULT, SAFETY, persist, pin, require

ROOT = "cn-issuer-disclosures-20261228"
PLAN = "c32b9668cf658dde0b54821557eb9a9e0f7ee2e8a968faf0226978590bae486a"
QUERIES = "f22658685d3c9348d49419821eb2e366ad7a73ee64d9755f4cd882cf38e1bf7f"
OUTPUT = "0417ef3676f29832abad40891a30ff46d87762a69fe21e8e9da5bfc0d636a4f3"
MAX_PAGES = 64
MAX_SIZE = 24 * 2**20
PER_PAGE = 4 * 2**20


class Directory:
    """Read a single allowed page and enforce the decoded byte limit before storing it."""

    def __init__(self, client, query, remaining):
        self.client = client
        self.query = query
        self.limit = min(PER_PAGE, remaining)

    def post(self, url, *, data, **options):
        require(url == API and data == self.query and self.limit > 0 and options.get("follow_redirects") is False,
                "Different public query")
        with self.client.stream("POST", url, data=data, **options) as response:
            require(response.status_code == 200 and str(response.url) == API, "Unverified disclosure origin")
            body = bytearray()
            for part in response.iter_bytes():
                require(len(body) + len(part) <= self.limit, "Too many directory bytes")
                body.extend(part)
            return httpx.Response(200, request=response.request, content=bytes(body))


def page_result(data, target, number, expected):
    batch = data.get("announcements") or []
    count = data.get("totalAnnouncement")
    require(type(count) is int and 0 <= count <= 120 and 1 <= number <= 4
            and (expected is None or count == expected)
            and len(batch) == min(30, count - 30*(number-1)), "Wrong page, count or notice limit")
    rows = [publication(row, *target) for row in batch]
    return count, rows


def scan(root, queries, client=None):
    require(pin(queries) == QUERIES and len(queries) == 32 and not (root / "refused.json").exists(),
            "Unverified issuer windows or refusal")
    ledger, records, summary = {}, {}, []
    used = 0
    for target in queries:
        total, received = None, []
        for page in range(1, 5):
            args = params(*target, page)
            key = pin(args)
            require(len(ledger) < MAX_PAGES and used < MAX_SIZE and key not in ledger, "Directory allowance exceeded")
            reader = Directory(client, args, MAX_SIZE-used) if client is not None else None
            body, version = read_page(root, args, reader)
            count, entries = page_result(body, target, page, total)
            total = count
            file = root / "directory" / (key + ".json.gz")
            size = len(gzip.decompress(file.read_bytes()))
            require(0 < size <= PER_PAGE and used+size <= MAX_SIZE, "Stored directory exceeds limit")
            used += size
            ledger[key] = [version, size]
            for record in entries:
                path = record[1]
                require(path not in records, "Repeated issuer document")
                records[path] = record
                received.append(path)
            if len(received) >= count:
                break
        require(len(received) == total, "Missing disclosure page")
        summary.append([*target, received])
    return dict(host="quantitative", source=PLAN, scope=QUERIES, groups=summary, receipts=ledger,
                records=records, size=used, **SAFETY)


def acquire(base, queries, plan):
    require(plan == PLAN and pin(queries) == QUERIES, "Changed public directory plan")
    root = base / ROOT
    with _command_lock(root, "notices") as acquired:
        require(acquired, "Concurrent notice collection")
        target = root / "queries.json"
        if not target.exists():
            write_json(target, queries)
        require(json.loads(target.read_bytes()) == queries, "Changed retained scope")
        with httpx.Client(follow_redirects=False, event_hooks={"response": [lambda r: refusal(root, r)]}) as client:
            original = scan(root, queries, client)
        require(scan(root, queries) == original, "Changed stored response")
        return pin(original)


def report(base=DEFAULT, *, save=False):
    root = base / ROOT
    facts = scan(root, json.loads((root / "queries.json").read_bytes()))
    require(pin(facts) == OUTPUT, "Changed disclosure directory")
    if save:
        persist(root / "inventory", facts)
    return dict(proof=pin(facts), pages=len(facts["receipts"]), size=facts["size"], files=len(facts["records"]),
                types=Counter(v[-1] for v in facts["records"].values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
