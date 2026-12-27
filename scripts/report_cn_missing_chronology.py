"""Explain all 240 missing historical issuer-months without supplying a replacement amount."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_missing_directory import REPLAY
from scripts.cn_missing_earnings import MISSING, pin, require
from scripts.report_cn_advanced_evidence import LOCKS
from scripts.report_cn_dated_repairs import keyed, load
from scripts.report_cn_late_checks import CONFIRMATION
from scripts.report_cn_late_cutoffs import DATES

REGISTER = "533f48d38b6c9df403d1ac5a23230f73e3d69f9f6b12b5a68ec9eef301d09863"


def documentary_status(row):
    roles = row["roles"]
    require(roles and all(v["publication"] < row["cutoff"] and v["citations"]
                          and not v["unreferenced"] for v in roles.values()), "Missing or late documentary evidence")
    earlier = [v for v in roles.values() if v["comparative"]]
    warning = row["original"] == "prior_caution"
    if earlier:
        require(len(earlier) == 1 and bool(earlier[0]["originals"]) == (not warning)
                and row["original"] in {"former_comparative", "prior_caution"}, "Wrong earlier source")
        return "prior_comparison_only" if warning else "earlier_original_verified"
    if warning:
        if any(v["state"] == "cancelled" for v in roles.values()):
            return "cancellation_warning"
        require(row["code"] == "001872.SZ", "Missing earlier comparison warning")
        return "different_comparative"
    require(row["original"] in {"prior_clean", "former_original"}, "Unexpected signed calculation")
    return "former_periods_verified" if row["original"] == "former_original" else "other_periods_verified"


def calendar(directory, dates, checks):
    previous = keyed(directory["records"], "code", "cutoff")
    missing = keyed(dates["records"], "issuer", "cutoff")
    require(not previous.keys() & missing.keys() and dates["previous"] == pin(dates["records"]),
            "Duplicated or changed historical key")
    later = {v["code"]: v for v in checks["records"]}
    require(len(later) == len(checks["records"]) and {c for c, _ in missing} == later.keys()
            == dates["later_audit"].keys(), "Missing annual review")
    records, separate = [], []
    for (code, cut), row in sorted(previous.items()):
        records.append(dict(code=code, cutoff=cut, source=row["reference"], reason="missing_provider_history",
                            evidence=documentary_status(row), caution=row["original"] == "prior_caution"))
    for (code, cut), row in sorted(missing.items()):
        v, p = dates["later_audit"][code], later[code]
        require(row["annual_absent"] and cut <= min(v["directory"], v["reported"])
                and max(v["directory"], v["reported"]) < v["next_public"] == v["next_provider"]
                == p["cutoff"] and p["day"] < p["cutoff"], "Wrong later annual date")
        records.append(dict(code=code, cutoff=cut, source=row["known"], reason="annual_unavailable",
                            evidence="no_prior_annual", caution=None))
        separate.append(dict(code=code, cutoff=cut, timing="same_day" if cut == v["directory"] else "later",
                             public=v["directory"], provider=v["reported"], following=p["cutoff"],
                             aligned=p["supported"], sole=p["sole"], warnings=p["issues"], exact=p["exact"]))
    return dict(records=sorted(records, key=lambda r: (r["code"], r["cutoff"])), later_audit=separate,
                sources=[REPLAY, DATES, CONFIRMATION], **LOCKS)


def describe(data, symbol=None, cutoff=None, following=False):
    rows = keyed(data["records"], "code", "cutoff")
    other = keyed(data["later_audit"], "code", "cutoff")
    require(bool(symbol) == bool(cutoff) and (not following or symbol), "Specify both symbol and cutoff")
    if symbol:
        key = symbol, cutoff
        require(key in rows, "Outside the 240 missing cases")
        detail = dict(record=rows[key])
        if following:
            require(key in other, "No separate later annual review")
            detail["outside_cutoff"] = other[key]
        return detail
    return dict(months=len(rows), issuers=len({c for c, _ in rows}), reasons=Counter(r["reason"] for r in rows.values()),
                documentary=Counter(r["evidence"] for r in rows.values() if r["caution"] is not None),
                cautions=sum(r["caution"] is True for r in rows.values()), timing=Counter(r["timing"] for r in other.values()))


def report(base, symbol=None, cutoff=None, *, following=False, save=False):
    root = base / MISSING
    packet = calendar(load(root / "documentary", REPLAY), load(root / "dates", DATES),
                      load(root / "grid-check", CONFIRMATION))
    proof = pin(packet)
    require(proof == REGISTER and len(packet["records"]) == 240 and len(packet["later_audit"]) == 143,
            "Different cutoff chronology")
    result = describe(packet, symbol, cutoff, following)
    if save:
        require(persist(root / "lookup", packet) == proof, "Different missing history register")
    return dict(proof=proof, **result, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--symbol")
    cli.add_argument("--cutoff")
    cli.add_argument("--following", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
