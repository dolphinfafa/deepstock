"""Exact income components at four original publication dates. No imputations or supplier tie breaks."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
from fractions import Fraction
import json
from pathlib import Path

from deepstock.data.store import DataStore
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_balances import AREA, EXTRA_FIELDS, PROBE, SCOPE, checked, contexts, plan, request
from scripts.capture_cn_prior_documents import PAPERS
from scripts.capture_cn_statement_versions import EXTRA
from scripts.cn_prior_sample import PRIOR, open_register
from scripts.cn_prior_scaled import CODES
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_statement_evidence import require

MANIFEST = "6bc26bcfe7f3bcd97c1f8f9ce441084c50ee56b67522c6aa3f83b12297dfcf50"
UNITS = "4d8ae811ef690e84628d3b91283bb2cf6d6a814a771b541ef691d3fbbf2af80d"
PARENT = "n_income_attr_p"
MONEY = (PARENT, *EXTRA_FIELDS[:-1])
METRICS = (PARENT, *EXTRA_FIELDS)
ROLES = ("prior", "current", "intervening", "comparison")


def token(value):
    if value is None:
        return "-"
    scaled = Fraction(value) * 100
    return amount(int(scaled)) if scaled.denominator == 1 else "!"


def residual(row):
    """Compute on the same literal row, without substituting a zero for a blank or rounding a cell."""
    fields = ("n_income", "minority_gain", PARENT)
    if any(row[k] is None for k in fields):
        return "missing"
    if any(token(row[k]) == "!" for k in fields):
        return "precision"
    net, minority, parent = [Fraction(row[k]) for k in fields]
    balance = net - minority - parent
    return "positive" if balance > 0 else "negative" if balance < 0 else "zero"


def variant(rows, field):
    values = {r[field] for r in rows}
    if values == {None}:
        return "null"
    if None in values:
        return "partial"
    if field in MONEY and any(token(v) == "!" for v in values):
        return "precision"
    return "single" if len(values) == 1 else "multiple"


def difference(prior, later, field):
    left, right = [variant(rows, field) for rows in (prior, later)]
    if left == right == "single":
        return "same" if prior[0][field] == later[0][field] else "changed"
    if "precision" in (left, right):
        return "precision"
    if "partial" in (left, right):
        return "partial"
    if "null" in (left, right):
        return "both_null" if left == right else "missing_prior" if left == "null" else "missing_later"
    a, b = [{r[field] for r in rows} for rows in (prior, later)]
    return "equal_sets" if a == b else "overlap" if a & b else "disjoint"


def outcome(rows):
    return "+".join(sorted({residual(r) for r in rows}))


def classify_date(row):
    day, period = row["f_ann_date"], row["end_date"]
    if not day or not period:
        return "missing"
    require(len(day) == len(period) == 8 and date.fromisoformat(day) and date.fromisoformat(period),
            "Unrecognized income dates")
    if day > "20201231":
        return "late"
    if not "20100101" <= period < day:
        return "outside"
    return "dated"


def read(base, *, progress=False):
    root = base / AREA
    require((root / "all.json").is_file() and not (root / "refused.json").exists(), "Missing verification")
    probe, rest = plan(base)
    parts = (probe, rest)
    inputs, store = contexts(base), DataStore(root)
    index, refs = defaultdict(list), {}
    count, status, flags, blank, fine = Counter(), Counter(), Counter(), Counter(), Counter()
    for stage, requests, version in zip(("probe", "all"), parts, (PROBE, MANIFEST), strict=True):
        register = json.loads((root / (stage + ".json")).read_bytes())
        require(pin(register["records"]) == version == register["sources"] and register["stage"] == stage
                and register["original"] == PRIOR and register["scope"] == SCOPE and register["holdout_locked"]
                and not register["strategy_input_approved"] and not register["returns_examined"],
                "Input scope, access or capture changed")
        for code, kind in requests:
            data, receipt = checked(root, store, inputs, code, kind)
            key = request(code, kind).key
            require(register["records"][key] == receipt and key not in refs, "Changed issuer or duplicate request")
            refs[key] = receipt
            count[kind] += len(data)
            for offset, r in enumerate(data):
                state = classify_date(r)
                status[state] += 1
                if state != "dated":
                    continue
                flag = str(r["update_flag"])
                require(flag in ("0", "1") and r["ts_code"] == code and str(r["report_type"]) == kind,
                        "Wrong statement identity")
                flags[kind + "/" + flag] += 1
                blank.update(k for k in METRICS if r[k] is None)
                fine.update(k for k in MONEY if token(r[k]) == "!")
                r["_offset"] = offset
                index[code, r["end_date"], r["f_ann_date"], kind].append(r)
            if progress and len(refs) % 250 == 0:
                print(json.dumps(dict(reverified=len(refs))), flush=True)
        require(refs == register["records"] and len(refs) == register["checked"] and dict(count) == register["rows"],
                "Mismatched response totals")
    return index, dict(requests=len(refs), rows=dict(count), dates=dict(status), flags=dict(flags),
                       missing=dict(blank), subfen=dict(fine), sources=pin(refs))


def exact(index, record, role):
    item = record["item"]
    code, prior, cutoff = item[0], item[1], item[6]
    period = prior[:4] + "1231" if role == "intervening" else item[8] if role == "current" else prior
    day, terms = record[role][-1]
    require("20100101" <= period < day < cutoff <= "20201231", "Publication outside its cutoff")
    kinds = sorted({k for k, _ in terms})
    require(kinds == ["4"] if role == "comparison" else set(kinds) <= {"1", "5"}, "Unexpected term")
    found = [r for k in kinds for r in index.get((code, period, day, k), ())]
    require(found and all((r["ts_code"], r["end_date"], r["f_ann_date"]) == (code, period, day) for r in found)
            and sorted([str(r["report_type"]), token(r[PARENT])] for r in found) == sorted(terms),
            "Incomplete or changed original occurrence")
    if role == "comparison":
        marks = [[str(r["update_flag"]), r["ann_date"], token(r[PARENT])] for r in found]
        require(sorted(marks) == record["marks"] and day == item[4] and len({m[0] for m in marks}) == len(found),
                "Changed comparison flags or announcement dates")
    if role == "prior":
        require(day == item[2] and all(token(r[PARENT]) == item[3] for r in found), "Different earlier release")
    if role == "current":
        require(day == item[9], "Different current date")
    return found


def condensed(rows):
    return [[str(r["report_type"]), str(r["update_flag"]), r["_offset"], residual(r)] for r in rows]


def sibling(rows):
    """Divergence in additional fields, even if two separately flagged parent amounts agree."""
    if len(rows) == 1:
        return "single_row"
    fields = [k for k in EXTRA_FIELDS if len({r[k] for r in rows}) != 1]
    return "+".join(fields) or "identical"


def split(rows):
    """Check both versions together. Exact arithmetic does not identify the beneficiary."""
    if len(rows) != 2:
        return "single"
    by_flag = {str(r["update_flag"]): r for r in rows}
    require(set(by_flag) == {"0", "1"}, "Expected both comparative flags")
    first, last = by_flag["0"], by_flag["1"]
    residuals = [residual(r) for r in (first, last)]
    if any(state in ("missing", "precision") for state in residuals):
        return "incomplete"
    totals = ("n_income", "minority_gain")
    if any(first[k] != last[k] for k in totals):
        return "different_components"
    if first[PARENT] == last[PARENT]:
        return "same_parent"
    return ("zero_0" if residuals[0] == "zero" else "zero_1" if residuals[1] == "zero" else "neither")


def analyze(index, record):
    rows = {role: exact(index, record, role) for role in ROLES}
    prior, later = rows["prior"], rows["comparison"]
    state, key = record["attributes"]["state"], record["item"]
    group = state if state in ("opposite", "different") else "scaled" if key[0][:6] in CODES else "other"
    change = {k: difference(prior, later, k) for k in METRICS}
    after = {str(r["update_flag"]): r for r in later}
    flags = {f: residual(v) for f, v in after.items()}
    compare = {f: {k: difference(prior, [v], k) for k in METRICS} for f, v in after.items()}
    extra = {k: sibling(x) for k, x in rows.items()}
    monetary = (PARENT, "n_income", "minority_gain")
    net_shift = [change[k] for k in monetary]
    sums_ok = all(outcome(x) == "zero" for x in rows.values())
    gross = (all(x in ("same", "changed") for x in net_shift) and
             all(outcome(rows[role]) == "zero" for role in ("prior", "comparison")))
    return dict(item=key, state=state, group=group, change=change, variants=extra, net=sums_ok,
                offsets={k: condensed(v) for k, v in rows.items()}, split=split(later), flags=flags, by_flag=compare,
                signature="/".join(net_shift) if gross else "unresolved",
                balances={k: outcome(v) for k, v in rows.items()},
                duplicate=extra["comparison"] not in ("single_row", "identical"),
                other_duplicate=any(extra[k] not in ("single_row", "identical") for k in ROLES[:-1]))


def same_pairs(records):
    """Change in other roles across cutoffs must never change the two dated endpoints."""
    pairs = {}
    for r in records:
        key = tuple(r["item"][:6])
        other = pairs.setdefault(key, r)
        require(r["group"] == other["group"] and r["state"] == other["state"] and r["change"] == other["change"]
                and all(r["offsets"][k] == other["offsets"][k] for k in ("prior", "comparison")),
                "Cutoff-dependent change to a fixed disclosure pair")
    return list(pairs.values())


def summary(rows):
    pairs = same_pairs(rows)
    selectors = dict(all=pairs, **{k: [p for p in pairs if p["group"] == k]
                                  for k in ("opposite", "different", "scaled", "other")})
    checks = {}
    for name, items in selectors.items():
        checks[name] = dict(pairs=len(items), changes={k: Counter(p["change"][k] for p in items) for k in METRICS},
                            split=Counter(p["split"] for p in items),
                            variants=Counter(p["variants"]["comparison"] for p in items),
                            income=Counter(p["signature"] for p in items),
                            flags={k: Counter(p["flags"].get(k, "absent") for p in items) for k in ("0", "1")},
                            prior=Counter(p["balances"]["prior"] for p in items),
                            later=Counter(p["balances"]["comparison"] for p in items))
    roles = {}
    for role in ROLES:
        uses = Counter(r["balances"][role] for r in rows)
        repeated = Counter(r["variants"][role] for r in rows)
        roles[role] = dict(balance=uses, variants=repeated)
    comparison = {f: {k: Counter(p["by_flag"][f][k] for p in pairs if f in p["by_flag"]) for k in METRICS}
                  for f in ("0", "1")}
    return dict(pairs=checks, flags=comparison, months=dict(uses=len(rows), roles=roles,
                complete=sum(r["net"] for r in rows), variants=sum(r["other_duplicate"] for r in rows),
                duplicate=sum(r["duplicate"] for r in rows)))


def disclosures(base, records):
    earlier = open_register(base / PAPERS / "scaled", UNITS)
    linked = {tuple(r["item"]): r for r in earlier["records"]}
    actual = {tuple(r["item"]): r for r in records if r["group"] == "scaled"}
    require(earlier["units_yuan"] == 1000 and not earlier["fen_precision_verified"]
            and len(actual) == len(linked) == 98 and linked.keys() == actual.keys()
            and all(r["separated"] and r["zero"] == "parent" for r in linked.values()),
            "Changed printed holder comparisons")
    matches = Counter((r["split"] + "/" + r["flags"]["0"] + "/" + r["flags"]["1"]) for r in actual.values())
    return dict(printed=UNITS, uses=len(linked), residuals=matches,
                strict_printed=Counter(actual[k]["split"] for k, v in linked.items() if v["printed_with_identity"]),
                other_issuers=len({r["item"][0] for r in records if r["group"] == "other"}))


def report(base=DEFAULT.parent, save=False, progress=False):
    source = open_register(base / EXTRA.name / "review", PRIOR)
    rows = source["records"]
    require(len(rows) == 19068 and len({tuple(r["item"][:6]) for r in rows}) == 5281,
            "Incomplete earlier receipt list")
    index, archive = read(base, progress=progress)
    checks = [analyze(index, r) for r in rows]
    published = disclosures(base, checks)
    result = summary(checks)
    require([result["pairs"][k]["pairs"] for k in ("different", "opposite", "scaled", "other")]
            == [4831, 409, 28, 13], "Different fiscal comparison groups")
    packet = dict(source=PRIOR, archive=archive, scaled=published, records=checks,
                  strategy_input_approved=False, returns_examined=False, holdout_locked=True)
    if save:
        persist(base / AREA / "review", packet)
    return dict(result, evidence=pin(packet), published=published, archive=archive,
                strategy_input_approved=False, returns_examined=False, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.save, args.progress), sort_keys=True))
