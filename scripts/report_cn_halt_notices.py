"""Corroborate dated intraday claims in the 2112 disputed sessions. No change to prices or execution."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

from deepstock.data.store import digest
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_public_reports import collect, resolve
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_halt_memos import HALTS, inspect, remaining, summary
from scripts.report_cn_historical_disclosures import ADDITIONS
from scripts.report_cn_interim_comparisons import API, check_entry, extract, norm, pinned
from scripts.report_cn_status_evidence import HALT_KEYS, TARGET, calendars, describe, evidence_tables, require
from scripts.report_cn_vintage_bridge import EVIDENCE

INDEX = "bed8c562781805c7ff8578a120404129279aa219dec94449a95b9bbff1b55b08"
SEARCH = "1307fe07982838d7b7af792c1cb2637c8e5a3956d5e4b3bf7dfe7935191aaf82"
UNCOVERED = "10c31106f1e16cc5d713c447a6e4b0b90186561f26511b02e206bae91363080b"
INVENTORY = "97871e1dcc933ab22b2b5d332cfaf8f31b3d96f0fdb58a753e08ed621cea121b"
OBSERVATIONS = "02a308a99c9d8abe5bb26e70992e69822812c83275cdb4c765703087ccfad640"


def search_terms(day, page):
    day = date.fromisoformat(day).isoformat()
    return dict(category="", column="szse", isHLtitle="false", pageSize="30", plate="", seDate=day + "~" + day,
                searchkey="\u5f02\u5e38\u6ce2\u52a8", secid="", sortName="", sortType="", stock="", tabName="fulltext",
                trade="", pageNum=str(page))


def notice_day(base, day):
    records = []
    receipts = []
    expected = None
    for page in range(1, 20):
        params = search_terms(day, page)
        path = base / "directory" / (pin(params) + ".json.gz")
        info = json.loads(path.with_suffix("").read_bytes())
        require(info["url"] == API and info["params"] == params and info["http"] == 200
                and digest(path) == info["sha256"], "Unverified halt directory")
        receipts.append([pin(params), info["sha256"]])
        raw = json.loads(gzip.decompress(path.read_bytes()))
        if expected is None:
            expected = raw["totalAnnouncement"]
        require(expected == raw["totalAnnouncement"], "Different page totals")
        rows = raw.get("announcements") or []
        for r in rows:
            fields = [r["secCode"], r["adjunctUrl"], r["announcementTitle"], r["announcementTime"], r["orgId"]]
            require(fields[0] and fields[4] and fields[1][10:20] == date.fromisoformat(day).isoformat(),
                    "Wrong issuer or publication day")
            records.append(fields)
        if len(records) >= expected:
            break
    require(len(records) == expected == len({(r[0], r[1]) for r in records}), "Incomplete halt directory")
    return records, receipts


def choices(gaps, index):
    keys = {(g["orig"][:6], g["day"]): (g["orig"], g["slot"]) for g in gaps}
    require(len(keys) == len(gaps), "Repeated security-day")
    selected = []
    for d, rows in index.items():
        for entry in rows:
            if (entry[0], d) in keys:
                full, slot = keys[entry[0], d]
                check_entry(entry[:4], full[:6], d)
                selected.append((slot == "other", d, full, entry[1], norm(entry[2]), entry[4]))
    return sorted(selected)


def lists(base, original):
    gaps = pinned(original / "halt-untimed.json", HALT_KEYS)
    index, receipts = {}, []
    for d in sorted({r["day"] for r in gaps}):
        index[d], extra = notice_day(base, d)
        receipts.extend(extra)
    links = choices(gaps, index)
    return gaps, index, receipts, links



FULL_DATE = re.compile(r"(?<![0-9])(20[0-2]\d)\u5e74(0?[1-9]|1[0-2])\u6708(0?[1-9]|[12]\d|3[01])\u65e5")
NINE = r"(?<![0-9])(?:0?9|\u4e5d)(?:[:\u65f6\u70b9])(?:30|\u4e09\u5341|\u534a)\u5206?"
TEN = r"(?<![0-9])(?:10|\u5341)(?:[:\u65f6\u70b9])(?:30|\u4e09\u5341|\u534a)\u5206?"
OPEN = re.compile(r"(?:\u5f00\u5e02|\u5f00\u76d8|" + NINE + ")")
HOUR = re.compile(r"(?:\u4e34\u65f6|\u5f00\u5e02)?\u505c\u724c(?:\u65f6\u95f4\u4e3a|\u65f6\u95f4|\u4e3a|\u8fbe|\u4e86)?(?:[1\u4e00]\u4e2a?\u5c0f\u65f6|60\u5206\u949f)")
END = re.compile(TEN + r"(?:\u540e|\u8d77|\u5f00\u59cb|\u6062\u590d\u4ea4\u6613|\u6062\u590d)?(?:\u590d\u724c|\u6062\u590d\u4ea4\u6613)")
SPAN = re.compile(NINE + r"\u8d77?(?:\u81f3|\u5230|[-~\u2014])+" + TEN)
LABELS = ("both_times", "opening_duration", "end_only", "duration_only", "start_only")


def date_value(hit):
    return "%04d%02d%02d" % tuple(map(int, hit.groups()))


def nearby(text, pos):
    """Only a locally attached full calendar date can place a notice on the expected day."""
    left = re.split(r"[\u3002;!?]", text[max(0, pos - 95):pos])[-1]
    right = re.split(r"[\u3002;!?]", text[pos:pos + 75])[0]
    start = list(FULL_DATE.finditer(left))
    if not start:
        return None, left[-28:] + right
    match = start[-1]
    prefix = left[match.end():]
    if len(prefix) > 44 or re.search("\u505c\u724c|\u590d\u724c", prefix):
        return None, left[-28:] + right
    return date_value(match), prefix + right


def clock(text, day):
    text = norm(text)
    times, different, undated = [], [], []
    for m in re.finditer("\u505c\u724c", text):
        stamp, clause = nearby(text, m.start())
        if re.search("\u672a\u505c\u724c|\u4e0d\u505c\u724c|\u4e0d\u4e88\u505c\u724c|\u4e0d\u518d\u505c\u724c|\u65e0\u9700\u505c\u724c|\u4e0d\u9700\u505c\u724c", text[max(0, m.start() - 4):m.start() + 2]):
            continue
        prefix = clause.split("\u505c\u724c")[0]
        if "\u4e0b\u5348" in prefix:
            continue
        opening = OPEN.search(prefix)
        duration = HOUR.search(clause)
        exact = SPAN.search(clause)
        end = END.search(clause)
        possible = ("both_times" if exact or opening and end else "opening_duration" if opening and duration
                    else "end_only" if end else "duration_only" if duration else "start_only" if opening else "")
        if not possible:
            continue
        check = [pos.end() for pos in [duration, exact, end] if pos]
        fragment = clause[:max(check)] if check else prefix
        if stamp == day and any(date_value(item) != day for item in FULL_DATE.finditer(fragment)):
            return "mixed_dates"
        if stamp == day:
            times.append(possible)
        elif stamp is None:
            undated.append(possible)
        else:
            different.append(possible)
    for m in END.finditer(text):
        stamp, clause = nearby(text, m.start())
        if stamp == day and not re.search("\u4e0d|\u672a|\u4e0b\u5348", clause.split(m[0])[0]):
            times.append("end_only")
        elif stamp is None:
            undated.append("end_only")
        elif stamp != day:
            different.append("end_only")
    if times:
        return min(times, key=LABELS.index)
    if different:
        return "different_day"
    if undated:
        return "undated"
    return "other_reference" if re.search("\u505c\u724c|\u590d\u724c", text) else "no_time"


def document_label(pages, symbol):
    full = norm("".join(pages))
    if not full:
        return "no_text"
    head = full[:650]
    dual = "9" if symbol.endswith("SH") else "2"
    if not re.search(r"(?<![0-9])" + symbol[:6] + r"(?:" + dual + r"\d{5})?(?![0-9])", head):
        return "no_code"
    if "\u5f02\u5e38\u6ce2\u52a8" not in head and "\u6ce2\u52a8\u5f02\u5e38" not in head:
        return "no_caption"
    if "\u8463\u4e8b\u4f1a" not in full and "\u80a1\u4efd\u6709\u9650\u516c\u53f8" not in full[-160:]:
        return "no_board"
    return "verified"


def signed_body(text):
    return bool(re.search("\u80a1\u4efd\u6709\u9650\u516c\u53f8(?:\u8463\u4e8b\u4f1a)?|\u80a1\u4efd\u516c\u53f8\u8463\u4e8b\u4f1a|\u8463\u4e8b\u4f1a[\u4e8c20]", text[-240:]))


def linkage(directory, original):
    gaps, index, receipts, links = lists(directory, original)
    require(pin(index) == INDEX and pin(receipts) == SEARCH and len(receipts) == 627 and len(index) == 623,
            "Unverified directory or chronological scope")
    chosen = {(v[2], v[1]): v for v in links}
    require(len(chosen) == len(links) == 1796, "Duplicate or missing same-day document")
    for (code, day), row in chosen.items():
        require(("\u5f02\u5e38\u6ce2\u52a8" in row[4] or "\u6ce2\u52a8\u5f02\u5e38" in row[4]) and day < ("20130101" if code.endswith("SH") else "20121217"),
                "Different issuer title or historical rule interval")
    return gaps, chosen, list(dict.fromkeys(r[3] for r in links))


def body(pages, c, day):
    text = norm("".join(pages))
    category = clock(text, day)
    status = document_label(pages, c)
    signature = signed_body(text)
    exact = category in ("both_times", "opening_duration")
    return dict(wording=category, identity=status, tail=signature,
                dated_hour=exact and status == "verified" and signature,
                text=sha256(text.encode("utf-8")).hexdigest(), pages=len(pages))


def cases(gaps, chosen, directory, original, additions):
    periods, _, _ = calendars(original, gaps, {})
    residual, earlier = remaining(gaps, periods)
    remainder, _ = inspect(directory, original, residual)
    _, direct, _, _ = evidence_tables(evidence=original)
    overlooked = [g for g in residual if (g["orig"], g["day"]) not in chosen]
    require(pin(overlooked) == UNCOVERED and len(overlooked) == 45, "Changed residual notice gap")
    evidence = []
    for row in gaps:
        code, day = key = row["orig"], row["day"]
        source = ("calendar" if periods[key] else "prior_memo" if key in earlier else "new_memo")
        previous = direct.get(key)
        require(bool(previous) == (row["slot"] in TARGET), "Wrong decision-day notice")
        meta = dict(**row, group=source, calendar=describe(periods[key]), previous=earlier.get(key),
                    control=previous["issuer_time"] if previous else None, memo=remainder.get(key))
        if key in chosen:
            partial = chosen[key][3]
            file, sha = resolve(partial, [original, additions, directory])
            check = body(extract(file), code, day)
            meta.update(notice=dict(check, sha256=sha, path=partial))
        evidence.append(meta)
    return evidence


def summarize(rows):
    hits = [r for r in rows if r.get("notice")]
    exact = [r for r in hits if r["notice"]["dated_hour"]]
    return dict(keys=len(rows), notices=len(hits), exchange=Counter(r["orig"][-2:] for r in hits),
                identity=Counter(r["notice"]["identity"] for r in hits),
                signed_tail=sum(r["notice"]["tail"] for r in hits),
                claims=Counter(r["notice"]["wording"] for r in hits), verified_hour=len(exact),
                verified_calendar=Counter(r["calendar"] for r in exact),
                verified_prior=Counter(r["previous"] for r in exact if r["previous"]),
                verified_new=Counter(r["memo"]["label"] for r in exact if r["memo"]),
                verified_focused=Counter(r["control"] or "no_issuer_time" for r in exact if r["slot"] in TARGET))


def stats(rows):
    groups = {k: [r for r in rows if r["group"] == k] for k in ("calendar", "prior_memo", "new_memo")}
    require(len(rows) == 2112 and [len(v) for v in groups.values()] == [1729, 114, 269], "Incomplete coverage")
    near = [r for r in rows if r["slot"] != "other"]
    require(len(near) == 307, "Wrong monthly subset")
    memos = groups["new_memo"]
    missing = [r for r in memos if not r.get("notice")]
    joint = defaultdict(Counter)
    for r in memos:
        tag = r.get("notice", {}).get("wording", "no_document")
        joint[r["memo"]["label"]][tag] += 1
    return dict(all=summarize(rows), monthly=summarize(near),
                first_and_last=summarize([r for r in near if r["slot"] in TARGET]),
                cohorts={k: summarize(v) for k, v in groups.items()},
                missing_45=summary({(r["orig"], r["day"]): r["memo"] for r in missing}), joint=joint)


def report(base, *, save=False):
    original, directory, additions = base / EVIDENCE.name, base / HALTS, base / ADDITIONS.name
    gaps, chosen, paths = linkage(directory, original)
    inventory = collect(paths, directory, [original, additions], "issuer-notices")
    require(inventory == INVENTORY, "Unregistered public notice manifest")
    observations = cases(gaps, chosen, directory, original, additions)
    data = dict(observations=observations, directory=INDEX, receipts=SEARCH, inventory=inventory, source=HALT_KEYS,
                strategy_input_approved=False, outcomes_examined=False, holdout_locked=True)
    require(pin(data) == OBSERVATIONS, "Changed issuer observation evidence")
    result = stats(observations)
    if save:
        persist(directory / "observation", data)
    return dict(result, checks=pin(data), inventory=inventory, strategy_input_approved=False,
                holdout_locked=True, input_changes=0, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save), sort_keys=True))
