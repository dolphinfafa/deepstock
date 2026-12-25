"""Offline audit of unresolved mainland name and halt observations. No status or open is replaced."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, time
import gzip
from html import unescape
from hashlib import sha256
import json
from pathlib import Path
import re

import numpy as np

from deepstock.data.cn_panel import DAILY, MAINLAND
from deepstock.research.portfolio.adapters.cn import _join, _opening_issue, exchange_symbol, status_history
from deepstock.research.portfolio.fundamentals import local_date
from deepstock.research.provenance import text_sha256
from scripts.capture_cn_panel_inputs import DEFAULT, reference, requests_for
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_filing_checks import ISSUER_SHA
from scripts.report_cn_listing_gaps import pinned_sessions
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_panel_admission import listing_bounds, verified_manifests
from scripts.report_cn_statement_evidence import TABLE, URL, require, verify_pdf

STATUS = TABLE.with_name("cn-status-notices-20261225.csv")
HALT = TABLE.with_name("cn-halt-times-20261225.csv")
STATUS_SHA = "88fa75629238848029ecedc4458d6084ca9aa58ad56bce9e3248bbd43ebeacd2"
HALT_SHA = "16f00ecca1c696e57fd699e17d182ca1ce80108206cf9416e5bbed68a8503fc3"
ST_KEYS = "3a71ffa7469a2c3efa8a6fdff9b29c2748fb45bcb249dd2c7f593fec7aada259"
HALT_KEYS = "693cefb605852c0397e6d4afa60a5785bfbe4b1996fc84f502a2f577b8b7b64c"
TARGET = {"month_end", "first_session"}


def known_intervals(notices):
    """Only compare explicitly timed S rows. Do not infer one from an untimed or resumption flag."""
    intervals = []
    for row in notices:
        if row["suspend_type"] != "S":
            continue
        duration = row["suspend_timing"]
        require(isinstance(duration, str), "Missing timing for control")
        start, end = duration.split("-")
        pair = tuple(time(*map(int, token.strip().split(":"))) for token in (start, end))
        require(pair[0] < pair[1], "Reversed control")
        intervals.append(pair)
    return tuple(sorted(intervals))


def development(root):
    archive, days, names, read = pinned_sessions(root)
    slots = calendar_slots(days)
    first, stop = listing_bounds(names, days)
    master = {r["ts_code"]: j for j, r in enumerate(names)}
    _, _, refs = reference(archive, "development")
    versions, pins = verified_manifests(root, "development", ["issuers"], days, names, refs)
    require(pins["issuers"]["versions_sha256"] == ISSUER_SHA, "Unpinned issuer archive")
    st, uncertain, controls = [], [], {}
    listings = 0
    for req in requests_for("issuers", "development", days, names):
        if req.api != "namechange":
            continue
        rows, version = archive.read(req)
        require(versions[req.key] == version, "Changed name history")
        code = req.params["ts_code"]
        j = master[code]
        _, known = status_history(code, days, rows)
        for i in np.flatnonzero(~known[first[j]:stop[j]]) + first[j]:
            if days[i] == names[j]["list_date"]:
                listings += 1
                continue
            st.append(dict(code=code, orig=exchange_symbol(code, days[i]), day=days[i], slot=slots.get(i, "other")))
    for i, day in enumerate(days):
        data = {api: read(day, api) if api in {"daily", "suspend_d"} else [] for api in DAILY}
        audit = Counter()
        indexed, halts = _join(day, data, set(master), audit)
        require(not audit["obsolete_code"], "Obsolete issuer mapping")
        for code, notices in halts.items():
            if code not in master or code not in indexed["daily"]:
                continue
            j = master[code]
            require(first[j] <= i < stop[j], "Quote outside listing interval")
            suspended = any(r["suspend_type"] == "S" and not r.get("suspend_timing") for r in notices)
            resumed = any(r["suspend_type"] == "R" for r in notices)
            issue = _opening_issue(notices, suspended, resumed)
            orig = exchange_symbol(code, day)
            if issue in {"unknown_halt_timing", "halt_quote_conflict"}:
                uncertain.append(dict(code=code, orig=orig, day=day, slot=slots.get(i, "other"), kind=issue))
            elif issue == "delayed_open":
                controls[orig, day] = known_intervals(notices)
    for rows in (st, uncertain):
        rows.sort(key=lambda r: (r["day"], r["code"]))
    require(pin(st) == ST_KEYS and pin(uncertain) == HALT_KEYS and listings == 1424 and len(controls) == 878,
            "Different gap population")
    ended = {r["ts_code"] for r in names if r["delist_date"] and r["delist_date"] <= days[-1]}
    return st, uncertain, controls, ended


def published(source):
    require(source.startswith(URL), "Expected a CNINFO notice")
    body = source.removeprefix(URL)
    match = re.fullmatch(r"finalpage/([0-9]{4}-\d\d-\d\d)/\d+\.[Pp][Dd][Ff]", body)
    require(match, "Invalid announcement URL")
    return date.fromisoformat(match[1]).strftime("%Y%m%d")


def evidence_tables(status=STATUS, halts=HALT, evidence=None):
    status_map, halt_map = {}, {}
    docs, sources = {}, set()

    def issuer(row, prefix):
        url = row["source"] if prefix == "document_" else row[prefix + "source"]
        identifier = row[prefix + "sha256"]
        require(re.fullmatch("[0-9a-f]{64}", identifier) and url not in docs, "Invalid issuer receipt")
        docs[url] = identifier
        return published(url)

    for target, path, expected in [(status_map, status, STATUS_SHA), (halt_map, halts, HALT_SHA)]:
        require(text_sha256(path) == expected, "Changed public notice review")
        with path.open(encoding="ascii", newline="") as file:
            for row in csv.DictReader(file):
                symbol, day = row["symbol"], row["session"]
                key = symbol, day
                require(MAINLAND.fullmatch(symbol) and key not in target and
                        local_date("20100101") <= local_date(day) <= local_date("20201231"), "Invalid key")
                if target is status_map:
                    require(issuer(row, "document_") == day and re.fullmatch(r"[1-9]\d*(?:\|[1-9]\d*)*", row["pages"]),
                            "Missing same-day notice")
                    if row["later_source"]:
                        later = issuer(row, "later_")
                        require(day < later <= row["later_effective"] and int(row["later_page"]) >= 1,
                                "Invalid subsequent date")
                else:
                    if row["issuer_source"]:
                        require(issuer(row, "issuer_") >= day and int(row["issuer_page"]) >= 1 and row["issuer_time"],
                                "Missing halt notice")
                    if row["public_source"]:
                        require(row["public_source"].startswith("https://") and row["public_time"],
                                "Missing public source")
                        sources.add(row["public_source"])
                    require(row["issuer_source"] or row["public_source"], "Missing time evidence")
                target[key] = row
    if evidence is not None:
        for url, identifier in docs.items():
            verify_pdf({"source": url, "document_sha256": identifier}, evidence)
    return status_map, halt_map, len(docs), len(sources)


def check_keys(st, uncertain, status, halts):
    for gaps, lookup in [(st, status), ([r for r in uncertain if r["slot"] in TARGET], halts)]:
        observed = {(r["orig"], r["day"]): r["slot"] for r in gaps}
        require(len(observed) == len(gaps) and observed == {k: row["slot"] for k, row in lookup.items()},
                "Mismatched gap or calendar slot")


CALENDAR = "https://data.eastmoney.com/stockcalendar/"
EVENT = re.compile(r'"EVENT_TYPE_CODE"\s*:\s*"023"\s*,\s*"LEVEL1_CONTENT"\s*:\s*"([^"]+)"')
CONTROL_HASH = "401e1f678577e96cdcf1bd50ae64e55c3dd145006593596930eeb52c4be7c32b"
CALENDAR_HASH = "d91340a02665c77cb8ea64b77c6f9256332cc3a65ae2ff22d152bb6eea0e22db"
HOUR = ((time(9, 30), time(10, 30)),)


def day_label(day):
    return day[:4] + "\u5e74" + day[4:6] + "\u6708" + day[6:] + "\u65e5"


def intervals(events, day):
    """Require explicit same-day start and end for every matched clause. Keep multiple intervals."""
    label = day_label(day)
    timing = re.compile(label + r"\s*(\d{1,2}):(\d\d)\s*-\s*" + label + r"\s*(\d{1,2}):(\d\d)(?![:\d])")
    values = []
    for item in events:
        matches = timing.findall(item)
        if len(matches) != 1 or item.count(label) != 2:
            return None
        h, m, h2, m2 = map(int, matches[0])
        if max(h, h2) > 23 or max(m, m2) > 59:
            return None
        first, last = time(h, m), time(h2, m2)
        if first >= last:
            return None
        values.append((first, last))
    return tuple(sorted(values))


def describe(periods):
    if periods is None:
        return "unresolved_interval"
    if not periods:
        return "no_interval"
    if periods == HOUR:
        return "0930_to_1030"
    if periods[0][0] > time(9, 30):
        return "after_0930"
    if periods[0][0] == time(9, 30):
        return "0930_other"
    return "before_0930"


def compare_notice(row, periods):
    """Measure consistency. A minute label cannot prove the second when trading ceased."""
    if not periods:
        return "no_interval"
    source = row["public_time"] or row["issuer_time"]
    first = periods[0][0]
    if source == "one_hour":
        return "duration_only" if periods == HOUR else "different"
    if source == "opening_hour":
        return "same" if periods == HOUR else "different"
    if source == "morning_unclear":
        return "unknown"
    partial = {"intraday_093003": time(9, 30), "intraday_093448": time(9, 34)}
    if source in partial:
        return "minute_only" if first == partial[source] else "different"
    expected = {"afternoon": time(13), "intraday_1355": time(13, 55), "intraday_1000": time(10)}
    require(source in expected, "Unrecognized time assessment")
    return "same_start" if first == expected[source] else "different"


def calendar_page(folder, symbol):
    code = symbol[:6]
    metadata = json.loads((folder / (code + ".json")).read_bytes())
    require(metadata["url"] == CALENDAR + code + ".html" and metadata["status"] in {200, 404},
            "Unexpected calendar source")
    if metadata["status"] == 404:
        return metadata, False, []
    raw = gzip.decompress((folder / (code + ".html.gz")).read_bytes())
    require(sha256(raw).hexdigest() == metadata["sha256"] and len(raw) == metadata["size"],
            "Calendar content changed")
    page = raw.decode(metadata["encoding"])
    identifiers = set(re.findall(r'"SECUCODE"\s*:\s*"([^"]+)"', page))
    require(symbol not in identifiers or len(identifiers) == 1, "Mixed identifiers on calendar page")
    identified = identifiers == {symbol}
    return metadata, identified, EVENT.findall(page) if identified else []


def calendars(evidence, gaps, controls):
    keyed = defaultdict(list)
    for r in gaps:
        keyed[r["orig"]].append(r["day"])
    records, summary, known = {}, {}, {}
    statuses = Counter()
    absent = Counter()
    for symbol, days in sorted(keyed.items()):
        info, identified, events = calendar_page(evidence / "supplement", symbol)
        statuses["identified" if identified else "no_identity" if info["status"] == 200 else "not_found"] += 1
        for day in days:
            lines = [s for s in events if day_label(day) in s]
            key = symbol + "/" + day
            require(key not in records, "Duplicate halt")
            records[key] = dict(identified=identified, hits=lines, status=info["status"], sha256=info["sha256"])
            if not lines:
                bucket = "date_missing" if identified else "not_found" if info["status"] == 404 else "no_identity"
                absent[bucket] += 1
            summary[symbol, day] = intervals(lines, day)
        for code, day in controls:
            if code == symbol:
                known[code, day] = intervals([s for s in events if day_label(day) in s], day)
    require(pin(records) == CALENDAR_HASH, "Calendar matches changed")
    return summary, known, {"pages": dict(statuses), "unmatched_dates": dict(absent)}


PAST = TABLE.with_name("cn-delisted-halts-20261225.csv")
PAST_SHA = "240266707ff18eb283594f4c18842195bede167e269fb3541c24016c213402b1"
FOCUS = TABLE.with_name("cn-halt-supplement-20261225.csv")
FOCUS_SHA = "53f487263da9786b0a932bea1d7f4f3aa13200a7e1975d9a5ae29ba61b8b0694"
MEMO = "https://q.stock.sohu.com/cn/"


def memo_labels(page, symbol, day):
    """Require the same code in the title and an explicit calendar day on each row."""
    title = re.search("<title>(.*?)</title>", page, re.I)
    require(title and "(" + symbol[:6] + ")" in title[1] and "\u91cd\u5927\u4e8b\u9879\u5907\u5fd8" in title[1],
            "Memo security mismatch")
    pairs = re.findall(r'<td class="e1">(.+?)</td>\s*<td class="e2">(.+?)</td>', page, re.S | re.I)
    return [unescape(re.sub("<[^>]+>", "", text)).strip() for dt, text in pairs
            if dt.strip() == local_date(day).isoformat()]


def memo_match(row, evidence, group="past"):
    require(group in {"past", "focus"}, "Invalid memo group")
    code = row["symbol"][:6]
    page = row["memo_source"].removeprefix(MEMO + code + "/")
    match = re.fullmatch(r"bw_([1-9]\d*)\.shtml", page)
    require(match and row["memo_source"] == MEMO + code + "/" + page, "Invalid memo page")
    if evidence is None:
        return
    directory = evidence / group / "memo" / code
    info = json.loads((directory / (match[1] + ".json")).read_bytes())
    body = gzip.decompress((directory / (match[1] + ".gz")).read_bytes())
    require(info["url"] == row["memo_source"] and info["http"] == 200 and len(body) == info["size"]
            and sha256(body).hexdigest() == info["sha256"] == row["memo_sha256"], "Changed memo")
    texts = memo_labels(body.decode("gb18030", errors="replace"), row["symbol"], row["session"])
    if row.get("assessment") == "repeated_intraday":
        for number in ("\u4e00", "\u4e8c"):
            clause = "\u4e34\u65f6\u505c\u724c\u7684\u516c\u544a\uff08" + number + "\uff09"
            require(any(clause in text for text in texts), "Missing numbered halt notice")
    require(any("\u505c\u724c" in t and sha256(t.encode()).hexdigest() == row["memo_text_sha256"] for t in texts),
            "No matching halt record")


def memo_review(gaps, evidence, path, expected, group):
    """Match each retrospective observation once, using the symbol in force on the day."""
    require(text_sha256(path) == expected, "Changed halt review")
    keys = {(r["orig"], r["day"]): r["slot"] for r in gaps}
    require(len(keys) == len(gaps), "Duplicate halt observation")
    results, sources = Counter(), Counter()
    with path.open(encoding="ascii", newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["symbol"], row["session"]
            require(keys.pop(key, None) == row["slot"], "Duplicate or unexpected halt date")
            if row["source"]:
                require(published(row["source"]) >= row["session"] and row["issuer_evidence"]
                        and re.fullmatch(r"[1-9]\d*", row["issuer_page"])
                        and re.fullmatch("[0-9a-f]{64}", row["document_sha256"]), "Wrong dated issuer evidence")
                if evidence is not None:
                    verify_pdf(row, evidence)
                sources["issuer_documents"] += 1
            memo_match(row, evidence, group)
            sources["dated_memos"] += 1
            if row["news_source"]:
                require(row["news_source"].startswith("https://"), "Invalid supplemental source")
                sources["press_references"] += 1
            require(row["source"] or row["news_source"], "Missing second source")
            results[row["assessment"]] += 1
    require(not keys, "Missing halt date")
    return {"support": dict(sources), "assessment": dict(results)}


def ended_evidence(gaps, ended, evidence=None, path=PAST):
    return memo_review([r for r in gaps if r["code"] in ended], evidence, path, PAST_SHA, "past")


def supplemental_evidence(gaps, ended, summary, evidence=None, path=FOCUS):
    """Exclude both prior calendar matches and the separately checked ended listings."""
    missed = [r for r in gaps if r["slot"] in TARGET | {"sessions_2_to_5"}
              and not summary[r["orig"], r["day"]]]
    extra = [r for r in missed if r["code"] not in ended]
    result = memo_review(extra, evidence, path, FOCUS_SHA, "focus")
    result["by_slot"] = dict(Counter(r["slot"] for r in extra))
    result["previously_reviewed_ended"] = len(missed) - len(extra)
    result["all_priority_misses"] = len(missed)
    return result


def coverage_by_listing(gaps, summary, ended):
    """Measure retrospective coverage bias. A later delisting cannot be a candidate filter."""
    groups = defaultdict(Counter)
    codes = {}
    for gap in gaps:
        symbol, day = gap["orig"], gap["day"]
        code = gap["code"]
        require(codes.setdefault(symbol, code) == code, "Ambiguous historical code")
        group = "ended_by_cutoff" if code in ended else "not_ended_by_cutoff"
        totals = groups[group]
        found = bool(summary[symbol, day])
        totals["dates"] += 1
        totals["with_interval"] += int(found)
        totals["focus_dates"] += int(gap["slot"] in TARGET)
        totals["focus_with_interval"] += int(gap["slot"] in TARGET and found)
        totals["alias_dates"] += int(symbol != code)
        totals["alias_with_interval"] += int(symbol != code and found)
    for code in codes.values():
        group = "ended_by_cutoff" if code in ended else "not_ended_by_cutoff"
        groups[group]["historical_codes"] += 1
    return dict(groups)


def adjacent_parts(original, candidate):
    """Same continuous minutes in a different number of rows. Keep the original evidence separate."""
    return (len(original) == 1 and len(candidate) > 1
            and (candidate[0][0], candidate[-1][1]) == original[0]
            and all(left[1] == right[0] for left, right in zip(candidate, candidate[1:])))


def summarize(gaps, rows, summary, known, controls):
    cross, slots, reasons = Counter(), defaultdict(Counter), defaultdict(Counter)
    for r in gaps:
        key = r["orig"], r["day"]
        periods = summary[key]
        bucket = describe(periods)
        slots[r["slot"]][bucket] += 1
        reasons[r["kind"]][bucket] += 1
        if key in rows:
            cross[compare_notice(rows[key], periods)] += 1
    exact = Counter()
    starts = Counter()
    for key, windows in known.items():
        if windows:
            starts["same_first_minute" if controls[key][0][0] == windows[0][0] else "different_first_minute"] += 1
        if not windows:
            exact["missing"] += 1
        elif controls[key] == windows:
            exact["same_intervals"] += 1
        elif {controls[key], windows} == {((time(9, 30), time(13)),), ((time(9, 30), time(11, 30)),)}:
            exact["midday_end_difference"] += 1
        elif adjacent_parts(controls[key], windows):
            exact["adjacent_parts"] += 1
        else:
            exact["different_intervals"] += 1
    return {"by_slot": dict(slots), "by_reason": dict(reasons), "notice_checks": dict(cross),
            "windows": dict(Counter(describe(p) for p in summary.values())),
            "multiple_intervals": sum(bool(p) and len(p) > 1 for p in summary.values()),
            "timed_controls": len(controls), "same_symbol_controls": dict(exact), "first_minute": dict(starts)}


def report(root, evidence, *, status=STATUS, halts=HALT, past=PAST, focus=FOCUS):
    st, uncertain, controls, ended = development(root)
    serial = [[s, d, [[a.isoformat(), b.isoformat()] for a, b in periods]]
              for (s, d), periods in sorted(controls.items())]
    require(pin(serial) == CONTROL_HASH, "Different explicitly timed intervals")
    names, times, files, pages = evidence_tables(status, halts, evidence)
    check_keys(st, uncertain, names, times)
    summary, known, coverage = calendars(evidence, uncertain, controls)
    assessment = summarize(uncertain, times, summary, known, controls)
    assessment["coverage_by_listing"] = coverage_by_listing(uncertain, summary, ended)
    assessment["ended_review"] = ended_evidence(uncertain, ended, evidence, past)
    assessment["supplemental_review"] = supplemental_evidence(uncertain, ended, summary, evidence, focus)
    return {"unresolved_names_beyond_listing": len(st), "unresolved_times": len(uncertain),
            "notice_pdfs_verified": files, "public_references": pages, "calendar_pages": coverage,
            "names": dict(Counter(r["assessment"] for r in names.values())),
            "cutoff_names": dict(Counter(r["assessment"] for r in names.values() if r["slot"] == "month_end")),
            "later_dates": sum(bool(r["later_effective"]) for r in names.values()),
            "halt_evidence": dict(Counter(r["public_time"] or r["issuer_time"] for r in times.values())),
            "calendar_diagnostic": assessment, "calendar_sha256": CALENDAR_HASH,
            "strategy_input_approved": False, "holdout_locked": True, "input_changes": 0,
            "executable_opens_added": 0, "returns_evaluated": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(report(args.root, args.evidence), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
