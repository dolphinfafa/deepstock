"""Check signed arithmetic and the dates of every outstanding prior component. No panel output."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import gzip
import json
from pathlib import Path
import sqlite3

from deepstock.data.cn_panel import Archive
from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.audit_cn_statement_timeline import FOLLOW_UP, persist, replay, verify_scope
from scripts.capture_cn_panel_inputs import DEFAULT, reference, requests_for
from scripts.capture_cn_statement_versions import EXTRA, records, request
from scripts.report_cn_correction_evidence import amount, pin, values
from scripts.report_cn_filing_checks import ISSUER_SHA
from scripts.report_cn_historical_disclosures import ADDITIONS, FORMER, documents
from scripts.report_cn_interim_comparisons import (
    check_entry, extract, full_report, headers, norm, parent, pinned,
)
from scripts.report_cn_panel_admission import verified_manifests
from scripts.report_cn_release_dates import DIRECTORY, INVENTORY, annual_review
from scripts.report_cn_statement_evidence import filings, require, verify_pdf
from scripts.report_cn_vintage_bridge import EVIDENCE

INDEX = "f6f2c77427aa253de412c696db7850e55b7c6c6c93428ad58c61c7fbf43dfe5d"
COMPARISONS = "16702190bfba7ad9c1dca85ac16910a6f46001e43a3718d068d0f63d41c3ae0a"
ORIGINALS = {
    ("001872.SZ", "20171231"): ("000022.SZ", "20180307", [(6, 35), (77, 28)]),
    ("002052.SZ", "20111231"): ("002052.SZ", "20120412", [(7, 9), (106, 66)]),
}
PRELISTING = ("601558.SH", "20100930")
POOL = """
CREATE TABLE pool AS
  SELECT d.c,d.cut,d.role,d.p,d.stamp,d.token,d.base_stamp,d.base_value,d.later_date,d.later_value,
         CASE WHEN s.missing>0 THEN 'missing'
              WHEN b.c IS NULL THEN 'outside'
              WHEN b.clean AND b.added_only AND b.alerts=0 THEN 'strict'
              WHEN b.clean AND b.added_only THEN 'comparative'
              WHEN b.aligned AND b.added_only AND b.alerts=0 THEN 'same_amount'
              WHEN b.base_period<>b.new_period THEN 'new_period'
              ELSE 'other' END AS tier,
         s.missing,s.conflict,s.alerts,CASE WHEN b.c IS NULL THEN 0 ELSE 1 END AS old_gap,
         v.d AS publication,v.token AS public_value,v.warning AS warned,
         m.d AS earliest,m.warning AS early_warning
  FROM detail d JOIN summary s ON s.src=d.src AND s.c=d.c AND s.cut=d.cut
  LEFT JOIN bridge b ON b.c=d.c AND b.cut=d.cut
  LEFT JOIN versions m ON m.c=d.c AND m.p=d.p AND m.kind='first'
  LEFT JOIN versions v ON (v.c,v.kind,v.p)=(d.c,'copy',d.p)
      AND v.d=(SELECT MAX(w.d) FROM versions w WHERE (w.c,w.kind,w.p)=(d.c,'copy',d.p) AND w.d<d.cut)
  WHERE d.src='joined' AND (b.c IS NOT NULL OR s.missing>0 OR s.conflict>0);
"""


def evidence_years(evidence, additions):
    path = additions / "comparisons" / "verified" / (COMPARISONS + ".json.gz")
    extra = json.loads(gzip.decompress(path.read_bytes()))
    require(pin(extra) == COMPARISONS and extra["claims"] == FOLLOW_UP, "Changed delayed annual reports")
    late = {r["issuer"]: r["timing"]["initial"] for r in extra["annual"]}
    require(len(late) == 9, "Wrong supplementary directory")
    return late, pinned(evidence / "annual-index.json", INDEX)


def original_day(code, period, stamp, late, index):
    require(period == "20191231", "Unverified annual residual")
    if not stamp:
        require(code in late, "Unknown annual disclosure")
        return late[code]
    dates, summaries = [], []
    for r in index[code[:6]]:
        if r["adjunctUrl"][10:14] != "2020":
            continue
        record = [r[k] for k in ("secCode", "adjunctUrl", "announcementTitle", "announcementTime")]
        when = check_entry(record, code[:6])
        title = norm(record[2])
        if full_report(title, period):
            dates.append(when)
        elif "\u6458\u8981" in title and full_report(title.replace("\u6458\u8981", ""), period):
            summaries.append(when)
    require(dates and summaries and min(dates) == stamp == min(summaries), "Different first summary or annual date")
    return stamp


def annual_fen(code, period, row, evidence):
    old, stamp, points = ORIGINALS[code, period]
    require(row["symbol"] == old == exchange_symbol(code, stamp) and row["publication"] == stamp and
            row["period"] == period and row["state"] == "unmarked", "Unverified historical identifier or title")
    verify_pdf(row, evidence)
    pages = extract(evidence / "pdf" / row["source"].rsplit("/", 1)[1].lower())
    readings = []
    for i, (pg, n) in enumerate(points):
        lines = pages[pg - 1].splitlines()
        require(int(row["second_page" if i else "first_page"]) == pg and parent(lines, n - 1),
                "Wrong annual parent field")
        tokens = list(values(lines[n - 1]))
        require(len(tokens) >= 2 and amount(tokens[0]) == row["amount_sha256"], "Wrong annual column")
        if i:
            h, _ = headers(pages, pg, n)
            require("\u5408\u5e76\u5229\u6da6\u8868" in h and ("\u672c\u671f" in h or "\u672c\u5e74" in h) and
                    ("\u4e0a\u671f" in h or "\u4e0a\u5e74" in h), "Missing consolidated statement header")
        readings.append(tokens[0])
    require(readings[0] == readings[1], "Summary and accounts disagree")
    return stamp, readings[0]


def read_values(source, target, scope, codes):
    """Only recover signed amounts that can be traced to the two pinned source sets."""
    a, b = Archive(source), Archive(target)
    days, names, refs = reference(a, "development")
    versions, pins = verified_manifests(source, "development", ["issuers"], days, names, refs)
    require(pins["issuers"]["versions_sha256"] == ISSUER_SHA, "Unverified original earnings")
    saved = verify_scope(target, scope)
    seen, result = set(), {}
    for req in requests_for("issuers", "development", days, names):
        code = req.params.get("ts_code")
        if req.api != "income" or code not in codes:
            continue
        base, version = a.read(req)
        later = request(code, "5")
        early, alt = records(b, later, offline=True)
        require(code not in seen and versions[req.key] == version and saved[later.key] == alt, "Changed income")
        seen.add(code)
        for r in base + early:
            stamp, p = r.get("f_ann_date"), r["end_date"]
            if not stamp or stamp > "20201231" or r["n_income_attr_p"] is None:
                continue
            fen = Decimal(str(r["n_income_attr_p"])).scaleb(2)
            require(fen.is_finite() and fen == int(fen), "Unrepresentable signed input")
            result[code, p, stamp, amount(int(fen))] = int(fen)
    require(seen == codes, "Missing issuer for arithmetic")
    return result


def arithmetic(period, cutoff, parts):
    """Return a hash of an exact integer result. No fallback to an earlier fiscal period."""
    needs = {"current": period}
    if period[4:] != "1231":
        prior = str(int(period[:4]) - 1)
        needs.update(annual=prior + "1231", interim=prior + period[4:])
    require(needs.keys() == parts.keys() and period[4:] in ("0331", "0630", "0930", "1231")
            and cutoff <= "20201231", "Missing or unexpected components")
    for role, (p, stamp, fen) in parts.items():
        require(p == needs[role] and p < stamp < cutoff and type(fen) is int, "Invalid version at this cutoff")
    total = parts["current"][2]
    if len(needs) == 3:
        total += parts["annual"][2] - parts["interim"][2]
    return amount(total)


def diagnosis(rows, numbers, independent, late, index):
    code, cut = rows[0]["c"], rows[0]["cut"]
    verdict = rows[0]["tier"]
    roles, anchors = {}, []
    objections = set()
    pending = []
    for d in rows:
        role, p, stamp, token = d["role"], d["p"], d["stamp"], d["token"]
        require((code, cut, verdict) == (d["c"], d["cut"], d["tier"]) and role not in roles and
                d["conflict"] == 0, "Repeated role or unresolved version")
        origin = "feed"
        if stamp is None:
            require(role in ("annual", "interim") and d["later_date"] is None, "Unexpected missing component")
            if (code, p) in independent:
                stamp, fen = independent[code, p]
                token = amount(fen)
                if (code, p) == PRELISTING:
                    require(role == "interim" and d["publication"] is None, "Changed comparative")
                    verdict_other = "prior_comparison"
                else:
                    require(role == "annual" and d["publication"] == stamp and d["public_value"] == token and
                            d["warned"] == 0, "A later annual copy needs review")
                    verdict_other = "prior_original"
                origin = verdict_other
                pending.append(origin)
            else:
                day = original_day(code, p, d["earliest"], late, index)
                require(day >= cut and role == "annual", "Missing earlier evidence")
                pending.append("same_day" if day == cut else "later")
                anchors.append([role, p, None, None, "unavailable", day])
                continue
        else:
            require(token and len(token) == 64, "Unknown financial amount")
            fen = numbers[code, p, stamp, token]
        if d["later_date"] and d["later_date"] >= stamp and d["later_value"] != token:
            objections.add("later_comparative")
        if d["publication"]:
            if d["public_value"] != token:
                objections.add("other_copy_amount")
            if d["warned"]:
                objections.add("title_warning")
            if d["publication"] != stamp:
                objections.add("copy_date")
        if verdict == "strict" and d["base_stamp"] is None:
            require(d["publication"] == stamp and d["public_value"] == token and d["warned"] == 0,
                    "Strict addition does not match the last signed copy")
        roles[role] = (p, stamp, fen)
        anchors.append([role, p, stamp, token, origin, d["publication"]])
    require(len(pending) == rows[0]["missing"] <= 1 and (not pending or verdict == "missing"),
            "Unsupported missing pattern")
    category = pending[0] if pending else verdict
    withheld = category in ("same_day", "later")
    result = None if withheld else arithmetic(roles["current"][0], cut, roles)
    require(verdict != "strict" or not objections, "Unresolved strict arithmetic")
    return dict(c=code, cut=cut, category=category, old_gap=bool(rows[0]["old_gap"]), terms=anchors,
                trailing_sha256=result, warnings=sorted(objections))


def classify(db, source, target, evidence, additions, former, scope):
    db.executescript(POOL)
    db.row_factory = sqlite3.Row
    groups = defaultdict(list)
    for d in db.execute("SELECT * FROM pool ORDER BY c,cut,role"):
        groups[d["c"], d["cut"]].append(d)
    primary = filings()
    independent = {k: annual_fen(*k, primary[k], evidence) for k in ORIGINALS}
    pair = documents(former, additions)["q3"]
    independent[PRELISTING] = ("20111031", pair[1])
    late, index = evidence_years(evidence, additions)
    if scope == "development":
        supplement, _ = annual_review(target, evidence, additions)
        require(not (late.keys() & supplement.keys()), "Overlapping annual supplement")
        late.update(supplement)
    amounts = read_values(source, target, scope, {c for c, _ in groups})
    result = [diagnosis(rows, amounts, independent, late, index) for rows in groups.values()]
    return result


def counts(rows):
    summary = {}
    for group in sorted({r["category"] for r in rows}):
        selected = [r for r in rows if r["category"] == group]
        notes = Counter(k for r in selected for k in r["warnings"])
        summary[group] = dict(months=len(selected), issuers=len({r["c"] for r in selected}),
                              previous_gap=sum(r["old_gap"] for r in selected),
                              complete=sum(r["trailing_sha256"] is not None for r in selected),
                              without_warning=sum(not r["warnings"] for r in selected), warnings=dict(notes))
    return summary


def report(source=DEFAULT, target=EXTRA, evidence=EVIDENCE, additions=ADDITIONS, former=FORMER,
           scope="development", save=False):
    db = sqlite3.connect(":memory:")
    try:
        db.execute("PRAGMA temp_store=MEMORY")
        prior = replay(db, source, target, evidence, scope, False)
        rows = classify(db, source, target, evidence, additions, former, scope)
    finally:
        db.close()
    cases = counts(rows)
    bundle = dict(scope=scope, upstream=prior["packet_sha256"], comparisons=COMPARISONS, directory=INDEX,
                  records=rows, strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)
    if scope == "development":
        bundle.update(supplement=DIRECTORY, documents=INVENTORY)
    require(cases["strict"]["months"] == 3694 and sum(r["old_gap"] for r in rows) == 6204 and
            sum(cases[key]["months"] for key in ("later", "same_day", "prior_original", "prior_comparison")) ==
            prior["monthly"]["joint_incomplete"], "Incomplete accounting")
    if save:
        persist(target / "review", bundle)
    return dict(scope=scope, packet_sha256=pin(bundle), months=len(rows), cases=cases, upstream=prior["packet_sha256"],
                strategy_input_approved=False, outcomes_examined=False, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--scope", choices=("priority", "development"), default="development")
    cli.add_argument("--save-register", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(*(args.base / root.name for root in (DEFAULT, EXTRA, EVIDENCE, ADDITIONS, FORMER)),
                            args.scope, args.save_register), sort_keys=True))
