"""Recover original C1 exception dates without sending a later calendar flag to a cutoff lookup."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from scripts.report_cn_activity_masks import DAILY_PIN, masks
from scripts.report_cn_component_profiles import conditions
from scripts.report_cn_monthly_halt_register import (
    BASE, DAYS, PROOF as HALTS, ROOT as BOOK, SAFETY, axis, exchange_symbol, load, persist, pin, require,
)
from scripts.report_cn_monthly_source_register import (
    EXTRA, GRID, ORIGINAL, PROOF as QUESTIONS, ROOT as SOURCE, grid, indexed, reconcile,
)
from scripts.report_cn_opening_checks import NOTICES_SHA, reviewed_notices
from scripts.report_cn_risk_publication import HOME, NAMES, PROOF as RISK
from scripts.report_cn_status_crosscheck import ALIASES, EVIDENCE
from scripts.report_cn_status_evidence import STATUS_SHA, evidence_tables, published
from scripts.report_cn_turnover_windows import ABSENT, BASIC, HALT, OFF, POSITIVE, WITHHELD, ZERO


ROOT = "cn-monthly-dated-flags-20261228"
CUT = "50cf8573f0d43ce19cd46dc659403d9348e145b58d41b294988b6e32a4240255"
PROOF = "da7c575b531741c460a98553545ce4dc9373a78867c770062fda494dcf693794"
INPUTS = [GRID, ORIGINAL, QUESTIONS, DAILY_PIN, DAYS, HALTS, NOTICES_SHA, STATUS_SHA, RISK]
ISSUES = {"shares", "risk", "band", "dispute", "listing"}


def labels(state, withheld, risk, band, dispute):
    """Classify only facts for this single date. Unknown and off have different meanings."""
    require(state in (ABSENT, BASIC, HALT, OFF, POSITIVE, ZERO), "Changed daily activity class")
    quoted = state in (POSITIVE, BASIC, ZERO)
    require((not (withheld or band) or quoted) and (not dispute or withheld) and not (state == OFF and risk),
            "Calendar evidence incompatible with daily state")
    result = []
    if state in (ABSENT, HALT, OFF, BASIC):
        result.append({ABSENT: "listing", HALT: "halt", OFF: "off", BASIC: "shares"}[state])
    if risk:
        result.append("risk")
    if band:
        result.append("band")
    if withheld:
        result.append("dispute" if dispute else "delay")
    return sorted(result)


def date_record(issuer, cut, day, offset, normal, state, held, unknowns, limits, disputes):
    require(0 <= offset <= 5 and (day == cut if not offset else day > cut), "Invalid calendar offset")
    s = exchange_symbol(issuer, day)
    k = s, day
    tags = labels(state, held, k in unknowns, k in limits, (issuer, day) in disputes)
    if not tags:
        return None
    return dict(issuer=issuer, symbol=s, cutoff=cut, day=day, offset=offset, ordinary_at_cut=bool(normal), flags=tags)


def verify_window(items, current, future):
    at, later = set(), set()
    require([r["offset"] for r in items] == sorted({r["offset"] for r in items}), "Repeated date in window")
    for row in items:
        for label in row["flags"]:
            if row["offset"]:
                later.add("off" if label == "off" else "later_"+label)
            else:
                at.add("cut_"+label)
    require(sorted(at) == current and sorted(later) == future, "Missing or misplaced calendar issue")


def treatment(a, row, proof):
    k = a["symbol"], a["day"]
    require(k == (row["symbol"], row["session"]) == (proof["symbol"], proof["day"]) and
            published(row["source"]) == a["day"] and not proof["published_before_day"] and
            proof["mature"] == (a["offset"] == 0) and proof["status"] == row["assessment"],
            "Mismatched status or publication")
    point = proof["clock"]
    return dict(symbol=k[0], day=k[1], cutoff=a["cutoff"], offset=a["offset"], ordinary=a["ordinary_at_cut"],
                directory=point, common=proof["duplicates"], opening_proven=False,
                near_midnight=point in ("00:00:00", "00:00:01"), controls=proof["controls"],
                assessment=row["assessment"], state=proof["state"], version=pin([a, row, proof]))


def assemble(entries, data, prior, questions, days, securities, states, flags, unknowns, limits, disputes):
    calendar = axis(days)
    positions = {r[0]: j for j, r in enumerate(securities)}
    normal = conditions(entries)["normal_quoted"]
    following = {tuple(r[:2]): r[2] for r in data["subsequent"]}
    require(len(following) == len(data["subsequent"]) and len(prior) == 39003 and normal.sum() == 231696,
            "Different source-calendar inputs")
    seen, at, later = set(), [], []
    for row, ordinary in zip(entries, normal, strict=True):
        code, cut = key = tuple(row[:2])
        _, offset, start = calendar[cut]
        j = positions[code]
        require(key not in seen and offset == 0 and states[start, j] == row[6], "Changed issuer or cutoff")
        seen.add(key)
        current, future = reconcile(row, prior, following)
        if key in questions:
            review = questions[key]
            require(ordinary and pin(row) == review["source"] and current == review["cutoff_flags"]
                    and future == review["retrospective"]["following"], "Changed source review")
        observations = []
        for i in range(start, start+6):
            state, held = int(states[i, j]), bool(flags[i, j] & WITHHELD)
            if state in (POSITIVE, ZERO) and not held and (code, days[i]) not in unknowns and (code, days[i]) not in limits:
                # Alias days still require the historical code for a status or notice match.
                if code not in ALIASES and (code, days[i]) not in disputes:
                    continue
            found = date_record(code, cut, days[i], i-start, ordinary, state, held, unknowns, limits, disputes)
            if found:
                observations.append(found)
                (later if found["offset"] else at).append(found)
        verify_window(observations, current, future)
    require(not prior and not following and len(seen) == 253720 and questions.keys() <= seen,
            "Unaccounted calendar evidence")
    return at, later


def inspect(base):
    days, securities, states, flags, _ = masks(base)
    data = grid(base)
    prior = indexed(load(base / EXTRA.name / "overlap", ORIGINAL)["rows"], (0, 1))
    questions = indexed(load(base / SOURCE / "register", QUESTIONS)["records"], ("issuer", "cutoff"))
    gaps = load(base / BOOK / "dates", HALTS)["records"]
    disputes = indexed(gaps, ("issuer", "day"))
    rules = reviewed_notices()
    notices, _, _, _ = evidence_tables(evidence=base / EVIDENCE.name)
    raw = base / HOME.name / NAMES / "review" / (RISK+".json.gz")
    risk = json.loads(gzip.decompress(raw.read_bytes()))
    back = indexed(risk["cases"], ("symbol", "day"))
    require(pin(risk) == RISK and risk["holdout_locked"] and not risk["strategy_input_approved"] and
            not risk["returns_examined"] and back.keys() == notices.keys() and len(back) == 72 and
            len(rules) == 58 and len(disputes) == 307 and len(questions) == 625, "Incomplete prior register")
    at, later = assemble(data["entries"], data, prior, questions, days, securities, states, flags, notices,
                         rules, disputes)
    observed = {(r["issuer"], r["day"]) for r in at+later if "dispute" in r["flags"]}
    require(observed == {k for k, r in disputes.items() if r["age"] == "mature"}, "Different dated interruptions")
    checks = []
    for row in at+later:
        k = row["symbol"], row["day"]
        if "risk" in row["flags"]:
            checks.append(treatment(row, notices[k], back[k]))
    require(len(checks) == 20 and len([r for r in at+later if "band" in r["flags"]]) == 9,
            "Different regulatory cases")
    cutoff = dict(host="server", scope="cutoff", records=at, **SAFETY)
    review = dict(host="server", scope="retrospective", cutoff=pin(cutoff), inputs=INPUTS, records=later,
                  treatments=checks, **SAFETY)
    return cutoff, review


def profile(records):
    return dict(dates=len(records), months=len({(r["issuer"], r["cutoff"]) for r in records}),
                overlapping=sum(len(r["flags"]) > 1 for r in records),
                flags=Counter(k for r in records for k in r["flags"]),
                issues=len({(r["issuer"], r["cutoff"]) for r in records if ISSUES.intersection(r["flags"])}),
                issue_days=sum(bool(ISSUES.intersection(r["flags"])) for r in records))


def counts(a, b):
    groups = {}
    for mark, rows in (("current", a["records"]), ("later", b["records"])):
        groups[mark] = profile(rows)
        groups[mark+"_ordinary"] = profile([r for r in rows if r["ordinary_at_cut"]])
    for n in range(6):
        groups[str(n)] = profile([r for r in (a if n == 0 else b)["records"] if r["offset"] == n])
    return groups


def lookup(cut, symbol, cutoff):
    require(cut["scope"] == "cutoff" and pin(cut) == CUT, "Only the original cutoff exception table is allowed")
    rows = [r for r in cut["records"] if (r["symbol"], r["cutoff"]) == (symbol, cutoff)]
    require(len(rows) <= 1 and all(r["day"] == cutoff and r["offset"] == 0 for r in rows),
            "Unexpected later or repeated observation")
    return dict(scope="cutoff", flags=rows[0]["flags"] if rows else None, **SAFETY)


def report(base=BASE, *, save=False, symbol=None, cutoff=None):
    if symbol is not None or cutoff is not None:
        require(not save and symbol and cutoff, "Read only with symbol and cutoff")
        return lookup(load(base / ROOT / "cutoff", CUT), symbol, cutoff)
    a, b = inspect(base)
    require(pin(a) == CUT and pin(b) == PROOF, "Different dated calendar")
    if save:
        persist(base / ROOT / "cutoff", a)
        persist(base / ROOT / "later", b)
    return dict(proof=PROOF, cutoff=CUT, counts=counts(a, b), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--symbol")
    cli.add_argument("--cutoff")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
