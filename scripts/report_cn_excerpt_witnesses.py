"""Reconcile all 39 original C1 cases without replacing OCR-only reports or publication dates."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timedelta
import json
from pathlib import Path

from scripts.report_cn_excerpt_fields import (
    CAPTURE, DEFAULT, EXCERPTS, LISTINGS, FOLDER, REQUEST, SAFETY, load, persist, pin, published_totals, require, stores,
)
from scripts.capture_cn_dated_excerpts import CONFIRMED, ROOT, scope
from scripts.report_cn_later_releases import read_original
from scripts.report_cn_original_witnesses import FOLDER as REPORTS, BASELINE
from scripts.report_cn_unresolved_evidence import SUBDIR, trace
from scripts.report_cn_other_leads import compact, period_head

PENDING = "6a00e25732134489cdfe99a1b46562a2a917ea3b26cc72d8a375558a88c35a38"
FIELDS = "f69efbbb2b2ddb60498e0b7a78585f6e34736d6eb377f63efa615b1732036dcd"
ANNUAL = "finalpage/2020-04-30/1207704387.PDF"
ORIGINAL = "8967fd97e216284d13521a98c2b0b3366becf76a5e0c9434ed234ae8c0aae541"
SUMMARY = "finalpage/2020-04-30/1207704379.PDF"


def compare_full(base, control, short):
    require(control["held"][ANNUAL] == [ORIGINAL, 7452498, ["server"]], "Wrong full annual report")
    result, tag = read_original(base, stores(base), ANNUAL, ORIGINAL)
    evidence = []
    for pages in result["pages"].values():
        period_head(compact(pages[6]), ["\u91d1\u6d32\u6148\u822a\u96c6\u56e2\u80a1\u4efd\u6709\u9650\u516c\u53f82019\u5e74\u5e74\u5ea6\u62a5\u544a\u5168\u6587", "\u516d\u3001\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e\u548c\u8d22\u52a1\u6307\u6807",
                                        "\u25a1\u662f\u221a\u5426", "2019\u5e742018\u5e74\u672c\u5e74\u6bd4\u4e0a\u5e74\u589e\u51cf2017\u5e74", "\u8425\u4e1a\u6536\u5165(\u5143)"])
        period_head(compact(pages[7]), ["\u91d1\u6d32\u6148\u822a\u96c6\u56e2\u80a1\u4efd\u6709\u9650\u516c\u53f82019\u5e74\u5e74\u5ea6\u62a5\u544a\u5168\u6587", "\u516b\u3001\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6307\u6807"])
        evidence.append(published_totals(pages[6], pages[7], full=True))
    require(len(evidence) == 2 and evidence[0] == evidence[1] == short["quarters"]
            and evidence[0]["parent"]["annual"] == short["value"], "Annual and quarterly table readings conflict")
    changes = sorted(k for k, v in evidence[0].items() if not v["equal"])
    require(changes == ["parent", "revenue"] and all(evidence[0][k]["direction"] == -1 and
            not evidence[0][k]["within_two_fen"] for k in changes), "Review quarterly differences")
    return dict(path=ANNUAL, source=ORIGINAL, text=tag, shorter=pin(short), conflicts=changes, substitute=False)


def check_term(role, term, pending, cutoff, excerpts, control):
    require(pending["source"] == pin(term) and term["period"] == pending["period"]
            and term["issuer"] == pending["issuer"] and term["publication"] == pending["stamp"] < cutoff,
            "Wrong position or cutoff")
    matches = {p: r for p, r in excerpts.items() if (r["issuer"], r["period"]) == (term["issuer"], term["period"])}
    result = dict(role=role, source=pin(pending), group=pending["group"], excerpts=[], matched=False, same_day=False,
                  quarter_conflict=False)
    if not matches:
        require(pending["group"] in ("coarse_statement", "later_only"), "Omitted excerpt")
        return result
    for path, item in matches.items():
        day = trace(path, control, pending["issuer"])
        require(day["date"] == item["day"] < cutoff and item["publication"] is None,
                "Undated, future or inferred filing day")
        result["excerpts"].append(dict(path=path, evidence=pin(item), directory=day))
        if path in LISTINGS:
            require(pending["group"] == "coarse_listing" and len(matches) == 2 and item["value"] is None
                    and item["pointer"] == 16, "Unexpected independent interim amount")
            continue
        require(path in EXCERPTS and len(matches) == 1 and item["unit"] == 1 and item["value"] == term["amount"],
                "Different signed summary or unit")
        same = item["day"] == term["publication"]
        if same:
            require(pending["group"] == "ocr_only" and not item["quarters"], "Unexpected same-day evidence")
        else:
            before = datetime.strptime(item["day"], "%Y%m%d")
            require(pending["group"] == "earlier_day"
                    and (before + timedelta(days=1)).strftime("%Y%m%d") == term["publication"],
                    "Wrong directory day")
        result.update(matched=True, same_day=same, quarter_conflict=path == SUMMARY)
    return result


def review(row, source, excerpts, control):
    require((row["code"], row["cutoff"], row["normal"]) == (source["code"], source["cutoff"], source["normal"]),
            "Different development observation")
    checks = [check_term(k, source["terms"][k], t, row["cutoff"], excerpts, control)
              for k, t in sorted(row["terms"].items())]
    require(checks and all(x["group"] == row["cause"] for x in checks), "Changed outstanding cause")
    exact = all(r["matched"] and r["same_day"] and not r["quarter_conflict"] for r in checks)
    return dict(code=row["code"], cutoff=row["cutoff"], normal=row["normal"], previous=row["cause"],
                terms=checks, excerpt_only=exact, quarter_conflict=any(x["quarter_conflict"] for x in checks),
                original_changed=False)


def report(base=DEFAULT, *, save=False):
    pending = load(base / SUBDIR / "unresolved", PENDING)
    original = load(base / REPORTS / "comparison", BASELINE)
    control = load(base / ROOT / "confirmed", CONFIRMED)
    materials = load(base / FOLDER / "fields", FIELDS)
    require(materials["host"] == "quantitative" and materials["capture"] == CAPTURE
            and materials["selection"] == scope(control) == REQUEST, "Unverified excerpts")
    short = materials["records"]
    prior = {(r["code"], r["cutoff"]): r for r in original["records"]}
    cross = compare_full(base, control, short[SUMMARY])
    records = [review(r, prior[r["code"], r["cutoff"]], short, control) for r in pending["records"]]
    terms = [v for r in records for v in r["terms"]]
    require(len(prior) == 2027 and len(records) == 39 and len(terms) == 80 and
            {x["path"] for v in terms for x in v["excerpts"]} == short.keys(), "Unreconciled excerpt positions")
    summary = dict(same_day=sum(r["excerpt_only"] for r in records),
                   normal=sum(r["excerpt_only"] and r["normal"] for r in records),
                   earlier_terms=sum(v["matched"] and not v["same_day"] for v in terms),
                   unresolved=Counter(r["previous"] for r in records if not r["excerpt_only"]),
                   conflicts=cross["conflicts"], conflict_months=sum(r["quarter_conflict"] for r in records))
    result = dict(inputs=[PENDING, BASELINE, CONFIRMED, FIELDS], records=records, annual=cross,
                  summary=summary, **SAFETY)
    if save:
        persist(base / FOLDER / "review", result)
    return dict(proof=pin(result), **summary, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
