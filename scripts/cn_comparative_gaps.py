"""Separate comparative disclosure gaps, listing history and four candidate public titles."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path
import re

from deepstock.data.cn_panel import Archive
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT, reference
from scripts.cn_comparative_reports import DATES, ROOT, SPELLINGS, ownership, supplement
from scripts.cn_comparative_titles import chronology, directory_symbol
from scripts.report_cn_advanced_evidence import LOCKS, pin, require
from scripts.report_cn_advanced_periods import selected
from scripts.report_cn_dated_repairs import load
from scripts.report_cn_interim_comparisons import norm


REGISTER = "5532fccc5a188196754f2bbaac1b573b6dbdd29437926eea5b22ac70880ede41"
MASTER = "ad7d626f027c61c7c32a9d304de8bee318b9b2db365d544200956278aac7e15f"
RESIDUAL = "a823b5855b9ff03eba8926c88f03e1bbefc634bd7f7a8dae722d5684f9f73a69"
UNUSUAL = "6d93ae6fdd1d2cff58053532a4a857ef57a168a7ff2441123d970841bd0baeb3"
OMITTED = "2cff538711d23b0cb25f62c2ef57bbf559c6ad0beebedf60ddcfef16c80b021e"
CANDIDATES = "60fb8cb8fb35a4916c676d63999a45c485ae5905e659c8fac841e37889f04987"
CONDITIONAL = "ddfb4be67ac5663f1e9fb6cb79dc8b779ead9889c8bb3b5309fea4b6f74c2dd6"
PROPOSED = {
    ("000767", "finalpage/2011-04-20/59296505.PDF"): ("2O11\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u5168\u6587", "20110331"),
    ("600073", "finalpage/2020-10-28/1208624680.PDF"): ("\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u5168\u6587", "20200930"),
    ("600629", "finalpage/2020-10-30/1208648376.PDF"): ("\u4e09\u5b63\u5ea6\u62a5\u544a", "20200930"),
    ("600708", "finalpage/2020-08-29/1208325898.PDF"): ("\u534a\u5e74\u62a5\u5168\u6587", "20200630"),
}
ADDITIONS = {
    "finalpage/2011-04-20/59296505.PDF": ["20110331", "000767", 226],
    "finalpage/2020-10-28/1208624680.PDF": ["20200930", "600073", 597],
    "finalpage/2020-10-30/1208648376.PDF": ["20200930", "600629", 561],
    "finalpage/2020-08-29/1208325898.PDF": ["20200630", "600708", 3511],
}
PLAN = [4, 4895, "d8f9a64e48b94bcb4483525c542a76df63fec60c0fb35fb065e9fb1bb08d28e4"]
SKIP = re.compile(r"\u6458\u8981|\u6b63\u6587|\u82f1\u6587|\u82f1\u8bed|English|H\u80a1|\u9999\u6e2f|\u5916\u6587|\u5916\u8bed|\u975e\u516c\u5f00|\u4e0a\u5e02\u516c\u544a\u4e66", re.I)
KINDS = ("\u5b63\u5ea6", "\u5e74\u62a5", "\u5e74\u5ea6", "\u5b63\u62a5", "\u534a\u5e74", "\u5e74\u4e2d", "\u4e00\u5b63", "\u4e09\u5b63", "\u534a\u5e74\u5ea6", "\u62a5\u544a")
SUFFIX = ("0331", "0630", "0930", "1231")


def identify(terms, papers, titles):
    requested = defaultdict(set)
    for (_, p, d, _), uses in terms.items():
        requested[directory_symbol(uses[0][2], d), d].add(p)
    residual, unusual, omitted = [], [], []
    for code, posts in sorted(papers.items()):
        for path, row in sorted(posts.items()):
            if path in titles:
                continue
            d = path[10:20].replace("-", "")
            hit, title = sorted(requested.get((code, d), [])), norm(row[2])
            if SKIP.search(title):
                continue
            common = [code, d, path[21:-4], title]
            if hit:
                residual.append([*common, hit, row[4]])
                if not any(selected(row, f"{int(d[:4])-i}{q}", True) for i in (0, 1, 2) for q in SUFFIX):
                    unusual.append([*common, hit])
            if not re.search(r"20[12][0-9]", title) and any(x in title for x in KINDS):
                omitted.append([*common, row[4]])
    require([pin(x) for x in (residual, unusual, omitted)] == [RESIDUAL, UNUSUAL, OMITTED]
            and [len(v) for v in (residual, unusual, omitted)] == [387, 13, 6], "Different residual scope")
    for (code, path), (expected, period) in PROPOSED.items():
        r = papers[code][path]
        key = [code, path[10:20].replace("-", ""), path[21:-4], expected]
        require(norm(r[2]) == expected and key + [r[4]] in omitted and key + [[period]] in unusual
                and path not in titles, "Unregistered alternate title")
    return [RESIDUAL, UNUSUAL, OMITTED]


def timing(start, code, period, reported, cutoff, state, rows):
    require(period < reported < cutoff and start <= cutoff and state in {"absent", "before", "after", "between"}
            and (state == "absent") == (not rows), "Invalid missing period or listing")
    gaps = []
    for issuer, p, date_text, *_ in rows:
        require(p == period and directory_symbol(code, date_text) == issuer and p < date_text < cutoff
                and date_text != reported, "Invalid inexact release")
        gaps.append((date.fromisoformat(reported) - date.fromisoformat(date_text)).days)
    if gaps:
        require(gaps == sorted(gaps, reverse=True) and
                ("before" if min(gaps) > 0 else "after" if max(gaps) < 0 else "between") == state,
                "Incorrect comparison against reported dates")
    status = "post_listing" if start <= period else "pre_listing_report" if reported < start else "pre_listing_period"
    return dict(listing=status, public_lags=gaps, nearest=min(map(abs, gaps)) if gaps else None)


def relevant(before, after, starts):
    claims, differences = [], []
    for a, b in zip(before["records"], after["records"], strict=True):
        symbol, cut, pair, group, active = a
        require(a[:3] == b[:3] and active.keys() == b[4].keys(), "Different comparison records")
        for role, (p, d, token, state, refs) in sorted(active.items()):
            candidate = b[4][role]
            require(candidate[:3] == [p, d, token], "Different dates, amounts or attributed period")
            added = candidate[4] if candidate[3:] != [state, refs] else []
            if added:
                require(not refs and state == "absent" and len(added) == 1 and added[0] in ADDITIONS
                        and ADDITIONS[added[0]][:2] == [p, symbol[:6]] and candidate[3] == "sole"
                        and after["titles"][added[0]][2] == d, "Existing or changed original")
            else:
                require(candidate[3:] == [state, refs], "Lost a registered alternative")
            if state not in {"absent", "before", "after", "between"}:
                continue
            dates = [before["titles"][v] for v in refs]
            flags = timing(starts[symbol], symbol, p, d, cut, state, dates)
            claims.append(dict(symbol=symbol, cutoff=cut, role=role, period=p, reported=d, state=state, group=group,
                               pair=pair, original=refs, conditional=added, listed=starts[symbol], **flags))
        if a != b:
            require(group == "absent" and b[3] in ("all_sole", "no_exact"), "Different unregistered group")
            differences.append([symbol, cut, group, b[3]])
    return claims, differences


def describe(claims):
    by_period, by_use = {}, Counter()
    for r in claims:
        key = (r["symbol"], r["period"])
        state = [r["listing"], bool(r["conditional"])]
        require(by_period.setdefault(key, state) == state, "Different issuer history")
        by_use[state[0]] += 1
    return dict(uses=len(claims), periods=len(by_period), issuers=len({k[0] for k in by_period}),
                months=len({(r["symbol"], r["cutoff"]) for r in claims}),
                listing=Counter(r[0] for r in by_period.values()), use_listing=by_use,
                dates=Counter(r["state"] for r in claims), roles=Counter(r["role"] for r in claims))


def measure(base):
    rows, terms, papers, _, _ = supplement(base)
    past = load(base / ROOT / "dates", DATES)
    require(pin(chronology(rows, terms, papers, SPELLINGS)) == DATES, "Original titles changed")
    checks = identify(terms, papers, past["titles"])
    extra = chronology(rows, terms, papers, SPELLINGS | PROPOSED)
    proposed = {p: extra["titles"][p] for p in ADDITIONS}
    require(pin(proposed) == CANDIDATES and pin(extra) == CONDITIONAL and pin(ADDITIONS) == PLAN[-1]
            and extra["titles"] == past["titles"] | proposed and not past["titles"].keys() & proposed.keys(),
            "Unrecognized title revision")
    files, _ = ownership(base, proposed)
    require(files["additional"] == ADDITIONS, "Existing supplemental documents")
    _, names, receipts = reference(Archive(base / DEFAULT.name), "development")
    require(pin(receipts) == MASTER, "Changed development master")
    starts = {r["ts_code"]: r["list_date"] for r in names}
    claims, changed = relevant(past, extra, starts)
    require(len(claims) == 427 and len(changed) == 7 and sum(bool(r["conditional"]) for r in claims) == 13,
            "Different missing chronology")
    return dict(records=claims, affected=changed, proposed=proposed, sources=[MASTER, DATES, *checks, CONDITIONAL],
                expectation=PLAN, conditional_only=True, **LOCKS)


def report(base, *, save=False):
    data = measure(base)
    key = pin(data)
    require(key == REGISTER, "Changed comparative chronology")
    if save:
        require(persist(base / ROOT / "missing", data) == key, "Different gap register")
    absent = [r for r in data["records"] if not r["original"]]
    present = [r for r in data["records"] if r["original"]]
    return dict(proof=key, absent=describe(absent), inexact=describe(present),
                months=len({(r["symbol"], r["cutoff"]) for r in data["records"]}),
                nearest=Counter("week" if r["nearest"] <= 7 else "longer" for r in present),
                minimum=min(r["nearest"] for r in present), maximum=max(r["nearest"] for r in present),
                titles=pin(data["proposed"]), possible_months=Counter(r[-1] for r in data["affected"]),
                possible_uses=sum(bool(r["conditional"]) for r in absent), conditional_only=True, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
