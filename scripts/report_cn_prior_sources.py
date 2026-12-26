"""Separate earlier interim releases, intervening annuals and comparative candidates at each original cutoff."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from scripts.audit_cn_statement_timeline import persist, replay, verify_scope
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_statement_versions import EXTRA, request
from scripts.cn_prior_directory import ALERTS, QUEUE
from scripts.report_cn_comparative_alerts import DEVELOPMENT, amounts, review
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_statement_evidence import require
from scripts.report_cn_vintage_bridge import EVIDENCE


def index_versions(rows):
    by_date, by_period = defaultdict(set), defaultdict(lambda: defaultdict(list))
    for code, typ, period, day, value in rows:
        require(typ in ("1", "4", "5") and period < day <= "20201231", "Invalid statement class or date")
        bucket = "comparison" if typ == "4" else "reported"
        by_period[code, period, bucket][day].append([typ, value])
        if bucket == "reported":
            by_date[code, day].add(period)
    return by_date, by_period


def history(index, code, period, cut, bucket="reported"):
    return [[d, sorted(v)] for d, v in sorted(index.get((code, period, bucket), {}).items()) if d < cut]


def active(group):
    day, entries = group
    candidates = sorted({v for _, v in entries})
    kinds = "+".join(sorted({k for k, _ in entries}))
    return day, (candidates[0] if len(candidates) == 1 else "?"), kinds, candidates


def versions(records):
    if len(records) == 1:
        return "single_day"
    values = {active(entry)[1] for entry in records}
    if values & {"?", "!", "-"}:
        return "unclear_history"
    return "multiple_same" if len(values) == 1 else "revised"


def comparison_state(entries, original, signs):
    _, new, _, candidates = active(entries)
    available = {v for v in candidates if v in signs}
    require(all(v in signs or v in ("!", "-") for v in candidates), "Unknown comparative candidate")
    adverse = set(candidates) - available
    if not adverse and len(candidates) == 1:
        return "opposite" if signs[original] * signs[new] < 0 else "different"
    if adverse:
        return "precision_or_missing"
    if original in available:
        return "includes_prior"
    return "excludes_prior"


def clock(day, reference):
    return "earlier" if day < reference else "later" if day > reference else "same"


def marked_candidates(target, rows):
    """Recover both supplier flags without selecting either. Verify the dated, typed raw literals."""
    expected = verify_scope(target, "development")
    requested = {(r[0], r[1], r[4]) for r in rows}
    matched = defaultdict(list)
    for code in sorted({r[0] for r in rows}):
        req = request(code, "4")
        key = req.key
        ref = json.loads((target / "requests" / "income" / (key + ".json")).read_bytes())
        payload = gzip.decompress((target / "native" / "income" / (key + ".json.gz")).read_bytes())
        require(ref["version"] == expected[key] and req.body == ref["request"]
                and sha256(payload).hexdigest() == ref["response_sha256"], "Unverified supplier flag")
        source = json.loads(payload, parse_float=Decimal)["data"]
        for row in source["items"]:
            record = dict(zip(source["fields"], row, strict=True))
            ident = (record["ts_code"], record["end_date"], record["f_ann_date"])
            if ident not in requested:
                continue
            flag, value = str(record["update_flag"]), record["n_income_attr_p"]
            require(ident[0] == code and str(record["report_type"]) == "4" and flag in ("0", "1"),
                    "Unrecognized comparison or supplier flag")
            token = "-"
            if value is not None:
                cents = Decimal(value) * 100
                require(cents.is_finite(), "Nonfinite source candidate")
                token = amount(int(cents)) if cents == int(cents) else "!"
            matched[ident].append([flag, record["ann_date"], token])
    require(matched.keys() == requested, "Missing flagged comparison")
    return {k: sorted(v) for k, v in matched.items()}


def flag_state(marks, day, candidates, old):
    require(sorted(t for _, _, t in marks) == sorted(t for _, t in candidates), "Flagged values changed")
    require(all(f in ("0", "1") for f, _, _ in marks), "Unknown source flag")
    flags = sorted(f for f, _, _ in marks)
    require(len(set(flags)) == len(flags), "Repeated flag in same-day candidates")
    terms = [f for f, _, v in marks if v == old]
    dates = {nominal for _, nominal, _ in marks}
    return dict(flags="+".join(flags), matches_original="+".join(terms) or "none",
                nominal="multiple" if len(dates) > 1 else "actual" if day in dates else "different")


def classify(row, index, signs, marked):
    code, prior, then, old, day, changed, cut, role, current, stamp, origin = row
    require(role == "interim" and prior[4:] in ("0331", "0630", "0930") and int(prior) + 10000 == int(current)
            and then <= day < cut <= "20201231" and stamp < cut and changed != old,
            "Different month or prior amount")
    calendar, terms = index
    annual = prior[:4] + "1231"
    earlier, intervening, latest = [history(terms, code, p, cut) for p in (prior, annual, current)]
    comp = history(terms, code, prior, cut, "comparison")
    require(earlier and intervening and latest and comp, "Missing active report or comparison")
    prev, year, recent, new = [active(items[-1]) for items in (earlier, intervening, latest, comp)]
    require(prev[:2] == (then, old) and new[:2] == (day, changed) and recent[0] == stamp
            and all(t[1] in signs for t in (prev, year, recent)), "Inconsistent active component or amount")
    periods = sorted(calendar.get((code, day), set()))
    relation = ("selected" if day == stamp else "other_current" if current in periods
                else "other_period" if periods else "no_release")
    annual_comp = history(terms, code, annual, cut, "comparison")
    if not annual_comp:
        annual_context = "absent"
    else:
        published, token = active(annual_comp[-1])[:2]
        annual_context = ("earlier" if published < year[0] else "unresolved" if token not in signs
                          else "same_amount" if token == year[1] else "different")
    state = comparison_state(comp[-1], old, signs)
    candidates = {v for v in new[3] if v in signs}
    old_matches = [t for t in earlier[:-1] if active(t)[1] in candidates]
    distinct = len(new[3])
    active_rows = len(comp[-1][1])
    cutoff_roles = []
    for name, p, kind in (("prior", prior, "reported"), ("annual", annual, "reported"),
                          ("current", current, "reported"), ("prior_comparison", prior, "comparison"),
                          ("annual_comparison", annual, "comparison")):
        if cut in terms.get((code, p, kind), {}):
            cutoff_roles.append(name)
    facts = dict(state=state, origin=origin, prior_class=prev[2], current_class=recent[2], annual_class=year[2],
                 prior_dates=versions(earlier), current_dates=versions(latest), annual_dates=versions(intervening),
                 comparison_dates=versions(comp), clock=clock(day, stamp), linkage=relation,
                 current_and_other=current in periods and len(periods) > 1, annual_comparison=annual_context,
                 comparison_vs_annual=clock(day, year[0]), same_prior_day=day == then,
                 matching_earlier_version=bool(old_matches), prior_is_candidate=old in candidates,
                 any_opposite=any(signs[old] * signs[v] < 0 for v in candidates),
                 competing_signs=len({signs[v] for v in candidates}) > 1,
                 candidate_count=distinct, repeats=active_rows > distinct, rows=active_rows,
                 cutoff_update=bool(cutoff_roles))
    tags = marked[code, prior, day]
    facts.update(flag_state(tags, day, comp[-1][1], old))
    return dict(item=row, marks=tags, attributes=facts, prior=earlier, intervening=intervening, current=latest,
                comparison=comp, annual_comparison=annual_comp, coincident=periods, on_cutoff=cutoff_roles)


def profile(records, fields, distinct):
    buckets = {key: defaultdict(set) for key in fields}
    for r in records:
        k = tuple(r["item"][:6]) if distinct else (r["item"][0], r["item"][6])
        for key in fields:
            buckets[key][k].add(r["attributes"][key])
    return {field: dict(Counter(str(next(iter(v))) if len(v) == 1 else "varies" for v in group.values()))
            for field, group in buckets.items()}


def summarize(records):
    require(records and len({(r["item"][0], r["item"][6]) for r in records}) == len(records),
            "Duplicated or empty month")
    all_fields = list(records[0]["attributes"])
    key_fields = ["state", "prior_class", "current_class", "annual_class", "annual_dates",
                  "annual_comparison", "clock", "linkage", "comparison_vs_annual", "same_prior_day",
                  "repeats", "competing_signs", "any_opposite", "candidate_count", "cutoff_update",
                  "flags", "matches_original", "nominal"]
    groups = {"all": records, "opposite": [r for r in records if r["attributes"]["state"] == "opposite"],
              "ambiguous": [r for r in records if r["item"][5] in ("?", "-", "!")],
              "off_date": [r for r in records if r["attributes"]["clock"] != "same"]}
    result = {}
    for name, subset in groups.items():
        fields = all_fields if name == "all" else key_fields
        result[name] = dict(months=profile(subset, fields, False), pairs=profile(subset, fields, True),
                            issuers=len({r["item"][0] for r in subset}),
                            on_cutoff=Counter(k for r in subset for k in r["on_cutoff"]))
    return result


def source_data(base):
    source = base / DEFAULT.name
    target = base / EXTRA.name
    stored = json.loads(gzip.decompress((target / "review" / (ALERTS + ".json.gz")).read_bytes()))
    require(pin(stored) == ALERTS and stored["original"] == DEVELOPMENT, "Different alert register")
    db = sqlite3.connect(":memory:")
    try:
        db.execute("PRAGMA temp_store=MEMORY")
        result = replay(db, source, target, base / EVIDENCE.name, "development", False)
        require(result["packet_sha256"] == DEVELOPMENT, "Changed original timeline")
        values, _ = amounts(db, source, target)
        _, regenerated = review(db, values)
        require(regenerated == stored["records"], "Changed original monthly diagnostics")
        records = db.execute("SELECT c,kind,p,d,token FROM stream WHERE kind IN ('1','4','5')")
        index = index_versions(records)
        signs = {k: (n > 0) - (n < 0) for k, n in values.items()}
    finally:
        db.close()
    return regenerated, index, signs


def report(base=DEFAULT.parent, save=False):
    rows, index, signs = source_data(base)
    marked = marked_candidates(base / EXTRA.name, rows)
    records = [classify(r, index, signs, marked) for r in rows]
    queue = [r["item"] for r in records if r["attributes"]["state"] != "different"]
    require(pin(queue) == QUEUE and len(records) == 19068
            and len({tuple(r[:6]) for r in rows}) == 5281, "Changed source pair coverage")
    packet = dict(records=records, original=ALERTS, queue_sha256=QUEUE, strategy_input_approved=False,
                  holdout_locked=True, returns_examined=False)
    require(len({r["item"][0] for r in records}) == 1302 and len(queue) == 1636, "Wrong issuer count")
    if save:
        folder = base / EXTRA.name / "review"
        path = folder / (QUEUE + ".json.gz")
        if not path.exists():
            raw = (json.dumps(queue, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode()
            with path.open("xb") as stream:
                stream.write(gzip.compress(raw, mtime=0))
        require(json.loads(gzip.decompress(path.read_bytes())) == queue, "Changed source review queue")
        persist(folder, packet)
    return dict(population=summarize(records), original=ALERTS, queue_sha256=QUEUE, packet_sha256=pin(packet),
                strategy_input_approved=False, holdout_locked=True, returns_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save-register", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.save_register), sort_keys=True))
