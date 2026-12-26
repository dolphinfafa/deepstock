"""Inspect rejected, empty and competing development filing histories. Never repair an input."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path

from deepstock.data.cn_panel import Archive
from deepstock.data.store import DataQualityError
from deepstock.research.portfolio.fundamentals import QUARTERS, earnings_vintages
from scripts.audit_cn_statement_timeline import amount_token, load_rows, persist, verify_scope
from scripts.capture_cn_panel_inputs import DEFAULT, reference, requests_for
from scripts.capture_cn_statement_versions import EXTRA, records, request
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_filing_checks import ISSUER_SHA, THROUGH
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_panel_admission import verified_manifests
from scripts.report_cn_statement_evidence import require

EXCEPTIONS = "12197d7e370ab4593bdb5a937d1bc555df5f1d1dea8867c91d76fb3cbb4b7346"


def original(root):
    archive = Archive(root)
    days, names, refs = reference(archive, "development")
    versions, pins = verified_manifests(root, "development", ["issuers"], days, names, refs)
    require(pins["issuers"]["versions_sha256"] == ISSUER_SHA, "Unverified disclosure archive")
    master = {n["ts_code"]: n for n in names}
    findings, histories = [], {}
    for req in requests_for("issuers", "development", days, names):
        if req.api != "income":
            continue
        rows, version = archive.read(req)
        require(versions[req.key] == version, "Changed provider receipt")
        code = req.params["ts_code"]
        first, stop = master[code]["list_date"], master[code]["delist_date"]
        if not rows:
            findings.append([code, first, stop, "empty", None, None, []])
            histories[code] = []
            continue
        keys = defaultdict(set)
        for r in rows:
            day = r.get("f_ann_date")
            if str(r["report_type"]) == "1" and day and day <= THROUGH:
                keys[r["end_date"], day].add(amount_token(r["n_income_attr_p"]))
        for (period, day), tokens in sorted(keys.items()):
            multiple = len(tokens) > 1
            if multiple or period[-4:] not in QUARTERS or day <= period:
                require(day < first, "Unexpected post-listing exception")
                findings.append([code, first, stop, "multiple" if multiple else "period", period, day, sorted(tokens)])
                histories[code] = rows
    require(pin(findings) == EXCEPTIONS, "Changed original filing exceptions")
    cuts = [days[i] for i, v in calendar_slots(days).items() if v == "month_end"]
    return findings, histories, cuts


def role_at(keys, period, stamp, cutoff):
    """Use actual publication strictly before the cutoff and identify all required periods."""
    dates = {}
    for p, d in keys:
        if d < cutoff:
            dates[p] = max(dates.get(p, ""), d)
    if stamp >= cutoff:
        return "not_visible"
    require(dates and period in dates, "Missing competing period")
    if dates[period] > stamp:
        return "superseded"
    latest = max(dates)
    if latest == period:
        return "current"
    if not latest.endswith("1231"):
        year = str(int(latest[:4]) - 1)
        if period == year + "1231":
            return "annual"
        if period == year + latest[4:]:
            return "interim"
    return "not_required"


def compare_terms(expected, stamp, entries):
    if not entries:
        return "absent"
    same = {t for d, t in entries if d == stamp}
    any_date = {t for d, t in entries}
    if not same:
        return "other_date_" + ("both" if set(expected) <= any_date else "partial" if any_date.intersection(expected)
                                else "different")
    if same == set(expected):
        return "same_date_both"
    return "same_date_partial" if same.intersection(expected) else "same_date_different"


def component_conflicts(rows, cutoffs):
    """Independently read the original adapter state just before each month-end."""
    timeline = [(r["announced_at"].strftime("%Y%m%d"), r["conflicting_input"]) for r in rows]
    require(timeline == sorted(timeline) and len(timeline) == len({d for d, _ in timeline}),
            "Unexpected order of issuer releases")
    result = []
    for cutoff in cutoffs:
        latest = next((flag for day, flag in reversed(timeline) if day < cutoff), False)
        if latest:
            result.append(cutoff)
    return result


def review(originals, histories, cutoffs, folder):
    versions = verify_scope(folder, "development")
    supplements = Archive(folder)
    outputs, conflicts, rejected, empty = [], set(), set(), set()
    replayed = set()
    for c, first, stop, label, p, d, tokens in originals:
        rows = histories[c]
        active = [x for x in cutoffs if first <= x < (stop or "99991231")]
        actual = [[r["end_date"], r["f_ann_date"]] for r in rows if str(r["report_type"]) == "1"
                  and r["f_ann_date"] and r["f_ann_date"] <= THROUGH]
        readings = {}
        for kind in ("5", "4"):
            req = request(c, kind)
            data, version = records(supplements, req, offline=True)
            require(version == versions[req.key], "Wrong supplementary version")
            matches = [[day, t] for _, _, period, day, t, _ in load_rows(c, kind, data) if period == p]
            raw_count = sum(x["end_date"] == p for x in data)
            readings[kind] = dict(total=len(data), raw_period=raw_count, matches=matches,
                                  state=compare_terms(tokens, d, matches) if label == "multiple" else None)
        uses = []
        if label == "empty":
            require(not rows and stop and stop <= cutoffs[0] and not active, "Unexpected active empty issuer")
            empty.add(c)
        elif label == "period":
            try:
                earnings_vintages(c, rows, THROUGH)
            except DataQualityError as exc:
                require("fiscal period" in str(exc), "Other rejected history")
            else:
                require(False, "Unexpectedly accepted period")
            rejected.update((c, x) for x in active)
        else:
            states, stats = earnings_vintages(c, rows, THROUGH)
            replayed.update((c, x) for x in component_conflicts(states, active))
            require(stats["conflicting_vintages"] == stats["conflicts_with_both_update_flags"],
                    "Unexpected competing flags")
            for x in active:
                role = role_at(actual, p, d, x)
                uses.append([x, role])
                if role in ("current", "annual", "interim"):
                    require((date.fromisoformat(x) - date.fromisoformat(first)).days < 365,
                            "Unexpected mature conflict")
                    conflicts.add((c, x))
        outputs.append(dict(code=c, first=first, stop=stop, group=label, period=p, publication=d, tokens=tokens,
                            comparison=readings, considered=uses, active=active, issuer_rows=len(rows)))
    require(conflicts == replayed, "Disagreement with original disclosure component flags")
    require(len(conflicts) == 6 and len(rejected) == 2 and len(empty) == 4
            and all((date.fromisoformat(x) - date.fromisoformat(r["first"])).days < 365
                    for r in outputs if r["group"] == "period" for x in r["active"]), "Changed cutoff coverage")
    return outputs


def report(base, *, save=False):
    findings, histories, cuts = original(base / DEFAULT.name)
    target = base / EXTRA.name
    result = review(findings, histories, cuts, target)
    conflicts = [r for r in result if r["group"] == "multiple"]
    uses = Counter(role for r in conflicts for _, role in r["considered"])
    packet = dict(records=result, source=ISSUER_SHA, keys=EXCEPTIONS, strategy_input_approved=False,
                  holdout_locked=True, outcomes_examined=False)
    if save:
        persist(target / "exceptions", packet)
    return dict(checks=pin(packet), groups=Counter(r["group"] for r in result), uses=uses,
                competing_issuers=len({r["code"] for r in conflicts}),
                controls={k: Counter(r["comparison"][k]["state"] for r in conflicts) for k in ("4", "5")},
                irregular_raw_matches={k: sum(r["comparison"][k]["raw_period"]
                                              for r in result if r["group"] == "period") for k in ("4", "5")},
                active_rejected=sum(len(r["active"]) for r in result if r["group"] == "period"),
                supplemental_empty={k: sum(r["comparison"][k]["total"] for r in result if r["group"] == "empty")
                                    for k in ("4", "5")},
                strategy_input_approved=False, input_changes=0, holdout_locked=True, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save), sort_keys=True))
