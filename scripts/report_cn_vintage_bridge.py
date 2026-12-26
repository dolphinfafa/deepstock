"""Reconcile original development earnings with dated supplements. No admission or value output."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

from deepstock.data.cn_panel import Archive
from deepstock.data.store import DataQualityError
from deepstock.research.portfolio.fundamentals import QUARTERS, local_date
from scripts.capture_cn_panel_inputs import DEFAULT, reference, requests_for
from scripts.capture_cn_statement_versions import (
    EXTRA, SIZES, TYPES, envelope, population, records, request, verify_or_save,
)
from scripts.report_cn_available_evidence import ALL, MATURE, components, observations
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_filing_checks import ISSUER_SHA, THROUGH, amount_digest
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_panel_admission import verified_manifests
from scripts.report_cn_statement_evidence import (
    GAP_SHA, PAGES_SHA, REVISION_SHA, filings, gap_archive, read_revisions, require,
)

CAPTURE = "3bf650a6fa6c2af37ef08f5e41ffe9c61ef58b0e"
PINS = {"priority": "e20354e9b7aa4bfb56f3ad0bd73cfe263bee972d91afe1d1348afdf57e526c8a",
        "development": "02336ac114c8a9623e9d346ac80ee8ac8d56a0dee92bcfd8b0d2c65aebd6e5fc"}
EVIDENCE = DEFAULT.with_name("cn-issuer-evidence-20261225")


def index(rows, code, typ, counts):
    """Preserve all competing amounts. A type never overrides another on a tie."""
    require(typ in {"1", "4", "5"}, "Wrong report class")
    values = defaultdict(lambda: defaultdict(set))
    counts["issuers"] += 1
    counts["empty"] += int(not rows)
    for row in rows:
        require(row["ts_code"] == code and str(row["report_type"]) == typ, "Wrong statement identity")
        counts["rows"] += 1
        day = row.get("f_ann_date")
        if not day:
            counts["no_actual"] += 1
            continue
        if local_date(day) > local_date(THROUGH):
            counts["after_end"] += 1
            continue
        counts["nominal_differs"] += int(day != row.get("ann_date"))
        p = row["end_date"]
        if p[4:] not in QUARTERS or local_date(p) >= local_date(day):
            counts["invalid_period"] += 1
            continue
        value = row.get("n_income_attr_p")
        fine = False
        if typ == "4" and type(value) in (float, int):
            cents = Decimal(str(value)).scaleb(2)
            fine = cents.is_finite() and cents != cents.to_integral_value()
        if fine:
            # An unrepresentable comparison must still block apparent agreement at this date.
            counts["quarantined_subfen"] += 1
            token = None
        else:
            token = amount_digest(value)
        slot = values[p][day]
        counts["repeated_value"] += int(token in slot)
        counts["missing_amount"] += int(value is None)
        slot.add(token)
    counts["periods"] += len(values)
    counts["dates"] += sum(len(days) for days in values.values())
    counts["ties"] += sum(len(v) > 1 for days in values.values() for v in days.values())
    return {p: {d: frozenset(v) for d, v in days.items()} for p, days in values.items()}


def union(original, earlier):
    joined = {p: days.copy() for p, days in original.items()}
    for p, days in earlier.items():
        for day, values in days.items():
            group = joined.setdefault(p, {})
            group[day] = group.get(day, frozenset()) | values
    return joined


def visible(series, cutoff):
    """The actual day itself is excluded. Do not fall back across a tie or a null."""
    local_date(cutoff)
    require(cutoff <= THROUGH, "Outside development")
    out = {}
    for p, days in series.items():
        stamp = max((d for d in days if d < cutoff), default=None)
        if stamp is not None:
            out[p] = stamp, days[stamp]
    return out


def snapshot(view):
    if not view:
        return "not_yet_available", {}
    needs = components(max(view))
    parts = {p: view[p] for p in needs.values() if p in view}
    if any(len(v) > 1 for _, v in parts.values()):
        return "conflicting_input", parts
    if len(needs) != len(parts) or any(None in v or not v for _, v in parts.values()):
        return "incomplete", parts
    return "available", parts


def compare_copy(row, history):
    days = history.get(row["period"], {})
    if not days:
        return "no_period"
    value = days.get(row["publication"])
    if value is None:
        return "another_date"
    if len(value) != 1 or None in value:
        return "uncertain_provider"
    if not row["amount_sha256"]:
        return "precision"
    return "exact" if row["amount_sha256"] in value else "different"


def public_check(copies, cutoff, candidate):
    """Only the most recent strictly earlier copy can corroborate a candidate."""
    if not copies:
        return "no_document"
    documents = [r for r in copies if r["publication"] < cutoff]
    if not documents:
        return "too_late"
    stamp = max(r["publication"] for r in documents)
    last = [r for r in documents if r["publication"] == stamp]
    if len(last) != 1:
        return "copy_tie"
    doc = last[0]
    if not doc["amount_sha256"]:
        return "precision"
    if candidate is None:
        return "no_candidate"
    day, values = candidate
    require(day < cutoff, "Candidate on or after cutoff")
    if len(values) != 1 or None in values:
        return "unresolved_value"
    if doc["amount_sha256"] not in values:
        return "different_value"
    if day != stamp:
        return "different_date"
    if doc["state"] in {"cancelled", "previous"}:
        return "title_warning"
    require(doc["state"] in {"unmarked", "updated"}, "Unverified title state")
    return "exact"


def group(labels):
    return "+".join(sorted(set(labels)))


def original_check(state, parts, baseline):
    """Check the independent hash timeline against the unchanged numeric reader."""
    if state == "invalid_history":
        return
    actual, values = snapshot(baseline)
    require(actual == state, "Mismatched original filing eligibility")
    if state == "available":
        expected = {p: (stamp, {amount_digest(value)}) for p, stamp, value in parts.values()}
        require(values == expected, "Wrong original component dates or signed amounts")


def change(base, combined):
    state, before = snapshot(base)
    follow, after = snapshot(combined)
    if follow != "available":
        return follow
    if not before:
        return "new_coverage"
    if max(after) != max(before):
        return "new_current"
    if any(after[p][1] != entry[1] for p, entry in before.items()):
        return "changed_value"
    if after == before:
        return "identical"
    if state == "incomplete" and all(after[p] == item for p, item in before.items()):
        return "added_only"
    return "changed_date"


def comparison(view, parts):
    """A later comparative can flag conflicting evidence. Never use it as the original."""
    relevant = [(view[p], v) for p, v in parts.items() if p in view and view[p][0] >= v[0]]
    if not relevant:
        return "none"
    if any(len(a[1]) != 1 or None in a[1] for a, _ in relevant):
        return "tie_or_null"
    if any(a[1] != b[1] for a, b in relevant):
        return "different"
    return "equal"


def trace_gap(needed, day, copies, v5, combined, change_kind, comp):
    """Return coverage of *all* prior missing parts, independently of current-period changes."""
    available = [v5.get(p) for p in needed]
    direct = all(v is not None and len(v[1]) == 1 and None not in v[1] for v in available)
    checks = [public_check(copies.get(p, []), day, v) for p, v in zip(needed, available, strict=True)]
    first = [public_check(copies.get(p, [])[:1], day, v) for p, v in zip(needed, available, strict=True)]
    matched = {"exact", "title_warning"}
    screened = (direct and set(checks) == {"exact"} and change_kind == "added_only"
                and all(v5[p] == combined.get(p) for p in needed) and comp in {"none", "equal"})
    return dict(all_dated=direct, first_exact=direct and set(first) <= matched,
                latest_exact=direct and set(checks) <= matched, latest_no_warning=set(checks) == {"exact"},
                same_period_added_only=change_kind == "added_only", screened=screened), group(checks)


def trace_known(day, parts, copies, five, four, result):
    """Audit the original 283 known differences and preserve each later disclosure date."""
    for period, stamp, value in parts.values():
        rows = copies.get(period)
        if not rows:
            continue
        doc = [r for r in rows if r["publication"] < day]
        if not doc:
            continue
        last = max(r["publication"] for r in doc)
        titles = [r for r in doc if r["publication"] == last]
        if len(titles) != 1 or not titles[0]["amount_sha256"]:
            continue
        old, new = titles[0]["amount_sha256"], amount_digest(value)
        if old == new:
            continue
        require(last < stamp < day, "Changed later provider observation")
        result["original_differences"] += 1
        prior = five.get(period, {}).get(last)
        comparator = four.get(period, {}).get(stamp)
        result["type5_original"] += int(prior == {old})
        result["type4_later"] += int(comparator == {new})
        result["both_clocks_and_values"] += int(prior == {old} and comparator == {new})


def public_versions(evidence):
    first = filings(evidence=evidence)
    extra = read_revisions(first, evidence=evidence)
    by_code = defaultdict(dict)
    for (code, period), row in first.items():
        by_code[code][period] = [row, *extra.get((code, period), [])]
    return by_code


class Reconciliation:
    def __init__(self):
        self.measures = defaultdict(Counter)
        self.evidence = sha256()
        self.firms = defaultdict(set)

    def check_month(self, code, day, state, parts, base, joined, five, four, copies, needed):
        m = self.measures
        m["mature"][state] += 1
        before = visible(base, day)
        original_check(state, parts, before)
        combined = visible(joined, day)
        after, candidate = snapshot(combined)
        outcome = change(before, combined)
        comp = comparison(visible(four, day), candidate) if after == "available" else "unresolved"
        m["outcome_" + state][outcome] += 1
        m["comparative_" + state][comp] += 1
        m["by_result"][after] += 1
        if state == "available":
            trace_known(day, parts, copies, five, four, m["known"])
        flags, label = {}, ""
        if state == "incomplete":
            require(needed and set(needed) == set(components(max(before)).values()) - set(before),
                    "Wrong prior component gap")
            flags, label = trace_gap(needed, day, copies, visible(five, day), combined, outcome, comp)
            m["gap_latest_copy"][label] += 1
            m["gap_first_vs_latest"][str(int(flags["first_exact"])) + "_" + str(int(flags["latest_exact"]))] += 1
            for key, valid in flags.items():
                m["gap_months"][key] += int(valid)
                if valid:
                    self.firms[key].add(code)
        elif needed:
            raise DataQualityError("Unexpected component gap in original evidence")
        if state != "available" or outcome != "identical" or comp in {"different", "tie_or_null"}:
            values = [(period, stamp, sorted(items, key=str)) for period, (stamp, items) in sorted(candidate.items())]
            row = (code, day, state, outcome, comp, values, flags, label)
            self.evidence.update((pin(row) + "\n").encode())
            m["diagnostics"]["exceptions"] += 1

    def issuer(self, name, rows, cutoffs, supplements, copies, gaps):
        code = name["ts_code"]
        m = self.measures
        sources = {"1": rows, **supplements}
        histories = {t: index(s, code, t, m["type_" + t]) for t, s in sources.items()}
        base, five, four = (histories[t] for t in ("1", "5", "4"))
        joined = union(base, five)
        for t, history in histories.items():
            for versions in copies.values():
                for i, doc in enumerate(versions):
                    key = "first_" if i == 0 else "additional_"
                    m[key + t][compare_copy(doc, history)] += 1
        listed = local_date(name["list_date"])
        for day, state, parts in observations(name, rows, cutoffs):
            m["listed"][state] += 1
            if (local_date(day) - listed).days < 365:
                continue
            require(state in MATURE, "Unknown mature population")
            self.check_month(code, day, state, parts, base, joined, five, four, copies, gaps.get(day))

    def summary(self, scope):
        m = self.measures
        require(m["mature"]["incomplete"] == 6204 and m["gap_latest_copy"].total() == 6204 and
                m["known"]["original_differences"] == 283 and m["mature"].total() == m["by_result"].total(),
                "Changed original deficit audit")
        for typ in ("1", "4", "5"):
            require(m["first_" + typ].total() == 739 and m["additional_" + typ].total() == 210,
                    "Copy register incomplete")
        if scope == "development":
            require(m["listed"] == ALL and m["mature"] == MATURE, "Different base sample")
            require(m["type_4"]["quarantined_subfen"] == 1, "Changed comparative precision quarantine")
        return dict(m, gap_issuers={k: len(v) for k, v in self.firms.items()},
                    exceptions_sha256=self.evidence.hexdigest())


def report(root=DEFAULT, target=EXTRA, evidence=EVIDENCE, scope="development"):
    require(scope in PINS, "Request needs a reviewed supplement manifest")
    size = SIZES[scope]
    codes = population(root)[:size]
    original, supplement = Archive(root), Archive(target)
    days, names, refs = reference(original, "development")
    versions, pins = verified_manifests(root, "development", ["issuers"], days, names, refs)
    require(pins["issuers"]["versions_sha256"] == ISSUER_SHA, "Unpinned issuer histories")
    by_code = {n["ts_code"]: n for n in names}
    cutoffs = [days[i] for i, label in calendar_slots(days).items() if label == "month_end"]
    requests = {r.params["ts_code"]: r for r in requests_for("issuers", "development", days, names)
                if r.api == "income"}
    gaps, dated = gap_archive(root)
    copies = public_versions(evidence)
    require(pin([gaps, dated]) == GAP_SHA and set(copies) <= set(gaps) <= set(codes) and len(cutoffs) == 108,
            "Changed documents, gaps or cutoffs")
    review = Reconciliation()
    captured, counts = {}, Counter()
    for code in codes:
        req = requests[code]
        rows, version = original.read(req)
        require(versions[req.key] == version, "Different base filing input")
        additions = {}
        for typ in TYPES:
            req = request(code, typ)
            additions[typ], captured[req.key] = records(supplement, req, offline=True)
            counts[typ] += len(additions[typ])
        review.issuer(by_code[code], rows, cutoffs, additions, copies.get(code, {}), gaps.get(code, {}))
    meta = envelope(codes, scope, captured, counts)
    verify_or_save(target, meta, CAPTURE, True)
    stored = json.loads((target / "manifests" / (scope + ".json")).read_bytes())
    require(stored["commit"] == CAPTURE and meta["versions_sha256"] == PINS[scope], "Different statement evidence")
    return dict(scope=scope, issuers=size, cutoffs=len(cutoffs), original=ISSUER_SHA, supplement=PINS[scope],
                first=PAGES_SHA, revisions=REVISION_SHA, gaps=GAP_SHA, measures=review.summary(scope),
                strategy_input_approved=False, trials_run=0, returns_evaluated=False, holdout_locked=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", choices=SIZES, default="development")
    parser.add_argument("--root", type=Path, default=DEFAULT)
    parser.add_argument("--target", type=Path, default=EXTRA)
    parser.add_argument("--evidence", type=Path, default=EVIDENCE)
    args = parser.parse_args()
    print(json.dumps(report(args.root, args.target, args.evidence, args.scope), sort_keys=True, allow_nan=False))
