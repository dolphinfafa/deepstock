"""Recheck closed SEC broadcasts at the accession and CIK levels. Keep pilot parse failures immutable."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import html
import json
from pathlib import Path
import re

from deepstock.data.sec_edgar import _HEADER_TITLE_ALIASES, _normalize, parse_filing_header
from deepstock.data.store import DataStore
from deepstock.strategies.us.sec_events import replay
from scripts.report_sec_pilot_delivery import DEFAULT_ROOT, END_UTC, PILOT, _read_only, parse_utc, pin, require, sessions
from scripts.report_us_feed_clocks import FEED, GUARDS, TARGET, locked, preserve
from scripts.report_us_feed_polls import POLL_ROWS, closed, parse, read
from scripts.report_us_halt_presence import append

CLOCKS = "96214789047b99870cc57450b63a2fd2f65d43acb4a7acbe40089d813abaaa3c"
ERROR = "unrecognised ITEM INFORMATION"
ITEM = re.compile(r"^[ \t]*ITEM INFORMATION:[ \t]*([^\r\n<]*)", re.MULTILINE)


def check_caption(record, body):
    """An empty item label supplies no event. Never assign one from the acceptance timestamp."""
    require(body["http_status"] == 200 and body["body"] and
            parse_utc(body["observed_at"]) == parse_utc(record["captured_at_utc"]),
            "Wrong original header response")
    facts = parse_filing_header(body["body"], record["accession"])
    literal = ITEM.findall(html.unescape(body["body"]))
    raw = [s.strip() for s in literal]
    aliases = [_HEADER_TITLE_ALIASES[_normalize(s)] for s in raw if _normalize(s) in _HEADER_TITLE_ALIASES]
    require(facts["form"] == record["form"] and facts["filed_date"] and record["filer_ciks"]
            and sessions.parse_acceptance(facts["acceptance_raw"]) == sessions.parse_acceptance(record["acceptance_raw"])
            and facts["items"] == record["items"] and facts["status"] == record["replay_status"]
            and facts["unknown_items"] == record["unknown_items"] and facts["reasons"] == record["reasons"],
            "Different original header content")
    if facts["status"] == "unparsed":
        require(raw == facts["unknown_items"] == [""] and facts["reasons"] == [ERROR]
                and not facts["items"] and not aliases, "Another header error")
        condition = "blank"
    else:
        require(len(aliases) == 1 and aliases[0] in facts["items"] and not facts["unknown_items"],
                "Unaccounted caption")
        condition = aliases[0]
    return dict(status=facts["status"], item=condition, lines=len(literal), evidence=pin(raw))


def prior_headers(root, store):
    out = {}
    with closing(_read_only(root / "events.sqlite3")) as db:
        cases = list(db.execute(
            "SELECT accession, form, header_error FROM sec_filing "
            "WHERE created_at_utc<? AND status='unparsed' ORDER BY accession", (END_UTC,)))
        for code, form, error in cases:
            parsed = replay._replay_entry(db, store, code)
            payload, digest, url = replay._load_capture(db, store, parsed["header_capture_version"], code)
            require(error == ERROR and parsed["capture_raw_sha256"] == digest and form == parsed["form"]
                    and url == parsed["header_url"], "Different original header issue")
            out[code] = dict(original=pin(parsed), body=digest, **check_caption(parsed, payload))
    require(len(out) == len(cases) == 39, "Different historical failure set")
    return out


def party_rows(entries, filings):
    groups = defaultdict(Counter)
    for entry in entries:
        key, cik = entry["accession"], entry["cik"]
        require(key in filings and entry["form"] == filings[key][0] and type(cik) is int and cik > 0,
                "Unknown issuer, accession or form")
        groups[key][cik] += 1
    distinct = sum(map(len, groups.values()))
    return {k: [[c, n] for c, n in sorted(v.items())] for k, v in groups.items()}, distinct - len(groups), len(entries) - distinct


def accumulate(items, poll, index, spans, parties):
    for code, group in items.items():
        append(spans[code], index)
        history = parties[code]
        if history and history[-1][-1] == group:
            history[-1][1] = poll
        else:
            history.append([poll, poll, group])


def coverage(rows, feed, filings, store, *, progress=False):
    require(feed["source"] == POLL_ROWS == pin(rows) and feed["pilot"] == PILOT
            and feed["discoveries"].keys() == filings.keys(), "Different SEC poll source")
    spans, parties = defaultdict(list), defaultdict(list)
    extra, repeat, entries = 0, 0, 0
    successful = []
    for i, (attempt, row) in enumerate(zip(feed["attempts"], rows, strict=True)):
        payload, digest = read(row, store)
        labels = parse(row, payload)
        require(attempt == [row["poll_id"], row["observed_at_utc"], row["status"], len(labels),
                            row["new_accessions"], digest, row["capture_version"]], "Different attempt")
        if labels:
            items, added, copies = party_rows(labels, filings)
            accumulate(items, row["poll_id"], len(successful), spans, parties)
            successful.append(i)
            extra += added
            repeat += copies
            entries += len(labels)
        if progress and (i+1) % 2500 == 0:
            print("polls", i+1, flush=True)
    require(successful == feed["success"] and extra + repeat == feed["summary"]["repeated_in_poll"]
            and entries == feed["summary"]["entries"], "Unreconciled feed occupancy")
    edges = {}
    for code, case in feed["discoveries"].items():
        require(spans.get(code, []) == case["runs"], "Changed first, last or intermediate receipt")
        if code not in spans:
            continue
        (first, last), = spans[code]
        lo, hi = [feed["attempts"][successful[k]] for k in (first, last)]
        history = parties[code]
        require(lo[0] == history[0][0] and hi[0] == history[-1][1]
                and lo[1] == case["observed"]["feed"], "Different interval endpoint")
        edges[code] = dict(indices=[first, last], proofs=[lo[5], hi[5]], parties=history,
                           ciks=sorted({c for _, _, v in history for c, _ in v}), right_censored=last+1 == len(successful))
    require(len(edges) == len(spans) == len(parties) == 3051, "Unexpected edge set")
    totals = dict(entries=entries, distinct_cik_extra=extra, repeated_cik=repeat, feed=len(edges),
                  right_censored=sum(r["right_censored"] for r in edges.values()),
                  registrants=Counter(str(len(r["ciks"])) for r in edges.values()),
                  composition_changes=sum(len(r["parties"]) > 1 for r in edges.values()))
    return edges, totals


def report(root=DEFAULT_ROOT, *, save=False, progress=False):
    feed = locked(TARGET / "polls", FEED)
    earlier = locked(TARGET / "earlier", CLOCKS)
    rows, _, filings = closed(root)
    store = DataStore()
    failures = prior_headers(root, store)
    require({k for k, v in earlier["observations"].items() if v["header"] != "stored"} == failures.keys()
            and all((v["status"] == "complete") == (earlier["observations"][k]["header"] == "replay")
                    for k, v in failures.items()), "Header classification changed")
    if progress:
        print("checked", len(failures), flush=True)
    edges, counts = coverage(rows, feed, filings, store, progress=progress)
    counts["issues"] = Counter(r["item"] for r in failures.values())
    result = dict(sources=[PILOT, FEED, CLOCKS], failures=failures, edges=edges, summary=counts, **GUARDS)
    proof = preserve(TARGET, "parties", result, save=save)
    return dict(proof=proof, **counts, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
