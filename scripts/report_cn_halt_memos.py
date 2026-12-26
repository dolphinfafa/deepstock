"""Read the 269 remaining dated memo checks, including absent, duplicate and conflicting records."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

from deepstock.research.provenance import text_sha256
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_interim_comparisons import norm, pinned
from scripts.report_cn_status_evidence import (
    FOCUS, FOCUS_SHA, HALT_KEYS, MEMO, PAST, PAST_SHA, calendars, memo_labels, require,
)
from scripts.report_cn_vintage_bridge import EVIDENCE

HALTS = "cn-halt-evidence-20261226"
REMAINING = "a71ee5121babbe390747e6215917d040dec13a66896e9d87c536b32ef37f9f32"
RESULT = "15b695ff0b9f875e166f1d1ba7d2a3e5e5a84fd5ccce5d08baf7c19d0bc1ff20"
PAGES = "539bafa3fb57d60ad0049b32874141888a5454c6b66cc59243185b3ee1ee1391"
ABSENT = {("600615.SH", "20110704"), ("000587.SZ", "20110829"), ("002388.SZ", "20130917")}


def remaining(gaps, intervals):
    previous = {}
    for f, sha in [(FOCUS, FOCUS_SHA), (PAST, PAST_SHA)]:
        require(text_sha256(f) == sha, "Previous memo evidence changed")
        with f.open(encoding="ascii", newline="") as file:
            for r in csv.DictReader(file):
                key = r["symbol"], r["session"]
                require(key not in previous and not intervals[key], "Unexpected overlapping review")
                previous[key] = r["assessment"]
    others = [g for g in gaps if not intervals[g["orig"], g["day"]] and (g["orig"], g["day"]) not in previous]
    require(len(previous) == 114 and pin(others) == REMAINING, "Wrong residual cohort")
    return others, previous


def page(folder, symbol, number, sessions):
    body = folder / (str(number) + ".gz")
    meta = json.loads(body.with_suffix(".json").read_bytes())
    raw = gzip.decompress(body.read_bytes())
    url = MEMO + symbol[:6] + "/bw_" + str(number) + ".shtml"
    require(meta["http"] == 200 and meta["url"] == url and len(raw) == meta["size"]
            and sha256(raw).hexdigest() == meta["sha256"], "Memo receipt mismatch")
    html = raw.decode("gb18030", errors="replace")
    state = {}
    for day in sessions:
        state[day] = memo_labels(html, symbol, day)
    return meta["sha256"], state


def classify(lines, day):
    """The cell date can be an announcement date. Do not move a later meeting or halt backwards."""
    target = date.fromisoformat(day).isoformat()
    flags = set()
    for v in lines:
        line = norm(v)
        original = re.search(r"\u505c\u724c\u8d77\u59cb\u65e5:(\d{4}-\d\d-\d\d)", line)
        recovery = re.search(r"\u6062\u590d\u4ea4\u6613\u65e5:(\d{4}-\d\d-\d\d)", line)
        if original and original[1] != target:
            flags.add("other_start")
            continue
        if recovery and recovery[1] != target:
            flags.add("resume_earlier" if recovery[1] < target else "resume_later")
        if "\u505c\u724c\u4e00\u5929" in line:
            future = re.search(r"\u505c\u724c\u4e00\u5929,(\d{4}-\d\d-\d\d)", line)
            flags.add("different_meeting_date" if future and future[1] != target else "full_day")
            continue
        if "\u505c\u724c\u534a\u5929" in line:
            flags.add("half_day")
        if re.search("\u505c\u724c(?:\u4e00|1)\u5c0f\u65f6", line):
            flags.add("duration")
        explicit = re.search(r"(?:(\d{4})\u5e74)?(\d\d?)\u6708(\d\d?)\u65e5(?:\u4e0a\u5348)?0?9:30[-\u81f3]10:30", line)
        iso = re.search(r"(\d{4}-\d\d-\d\d)(?:\u4e0a\u5348)?0?9:30[-\u81f3]10:30", line)
        if explicit or iso:
            matches = ((explicit[1] or day[:4]) == day[:4] and int(explicit[2]) == int(day[4:6])
                       and int(explicit[3]) == int(day[-2:])) if explicit else iso[1] == target
            flags.add("first_hour" if matches else "wrong_month_day")
        if "\u4e0b\u5348" in line or "13:00" in line:
            flags.add("afternoon")
        if "13:00" in line:
            flags.add("1300")
        if "\u5f00\u5e02\u8d77" in line:
            flags.add("from_open")
        if "\u8fde\u7eed\u505c\u724c" in line:
            flags.add("continuous")
        if "\u76d8\u4e2d" in line:
            flags.add("intraday")
    if not lines:
        label = "no_halt_row"
    elif ("resume_earlier" in flags or "wrong_month_day" in flags or
          "full_day" in flags and "duration" in flags or "afternoon" in flags and "first_hour" in flags):
        label = "ambiguous"
    else:
        priority = ["first_hour", "duration", "from_open", "1300", "afternoon", "intraday", "continuous"]
        label = next((k for k in priority if k in flags), "other")
    return dict(label=label, flags=sorted(flags), rows=len(lines), distinct=len(set(lines)))


def inspect(root, original, gaps):
    groups, checks, receipts = defaultdict(list), [], []
    results, hits = {}, set()
    require(pinned(root / "missing-269.json", REMAINING) == gaps, "Different memo keys")
    for item in gaps:
        groups[item["orig"]].append(item["day"])
    for symbol, days in sorted(groups.items()):
        paths, matches, text = {}, defaultdict(list), defaultdict(list)
        for source in (original / "past", original / "focus", root):
            folder = source / "memo" / symbol[:6]
            for f in folder.glob("*.gz"):
                paths.setdefault(int(f.stem), folder)
        for number, folder in sorted(paths.items()):
            key, pages = page(folder, symbol, number, days)
            receipts.append([symbol, number, key])
            for d, snippets in pages.items():
                relevant = [t for t in snippets if "\u505c\u724c" in t]
                if relevant:
                    hits.add((symbol, number))
                    text[d].extend(relevant)
                    matches[d].append([number, key, [sha256(v.encode()).hexdigest() for v in relevant]])
        for d in sorted(days):
            checks.append([symbol, d, matches[d]])
            results[symbol, d] = classify(text[d], d)
    require(pin(receipts) == PAGES and checks == pinned(root / ("residual-" + RESULT + ".json"), RESULT),
            "Different residual pages or line identities")
    require({k for k, x in results.items() if not x["rows"]} == ABSENT, "Changed residual misses")
    return results, dict(pages=len(receipts), matched_pages=len(hits), names=len(groups),
                         multi_page=sum(len(r[-1]) > 1 for r in checks))


def summary(results):
    return dict(days=len(results), found=sum(bool(r["rows"]) for r in results.values()),
                rows=sum(r["rows"] for r in results.values()), unique=sum(r["distinct"] for r in results.values()),
                labels=Counter(r["label"] for r in results.values()),
                flags=Counter(x for r in results.values() for x in r["flags"]))


def report(base):
    original, root = base / EVIDENCE.name, base / HALTS
    gaps = pinned(original / "halt-untimed.json", HALT_KEYS)
    calendar, _, _ = calendars(original, gaps, {})
    subset, _ = remaining(gaps, calendar)
    results, stats = inspect(root, original, subset)
    return dict(stats, cohort=summary(results), receipts=PAGES, evidence=RESULT,
                strategy_input_approved=False, changes=0, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(cli.parse_args().base), sort_keys=True))
