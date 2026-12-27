"""Attribute monthly source questions to dated fields on the development archive, without selecting securities."""
from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np

from scripts.cn_release_stream import roles
from scripts.capture_cn_turnover_controls import controls, kind
from scripts.report_cn_activity_masks import masks
from scripts.report_cn_development_evidence import (
    AREA, DATED, DEFAULT, GRID, MATRIX, MISSING, POPULATION, PROFILE, SAFETY, counters, documents, exchange_symbol,
    grid, keyed, load, persist, pin, profiles, require,
)
from scripts.report_cn_indicator_controls import REGISTER as INDICATORS, market_match, rate_match
from scripts.report_cn_share_exercise import (
    ADDITIONS, CODE, FINAL, LISTING, NOTICE, REFRESH, ORIGINAL, report as exercise,
)
from scripts.report_cn_turnover_alignment import REGISTER as ALIGNMENT
from scripts.report_cn_turnover_controls import (
    PRIMARY, REGISTER as PAIRED, SCOPE, batches, measure, pairing, primary,
)
from scripts.report_cn_turnover_notices import REGISTER as NOTICES
from scripts.report_cn_turnover_windows import DAILY_PIN, REGISTER as WINDOWS, calendar

EXERCISE = "96f3345a47c63816c6fc6850533b44d6ca22c0c58ed706051297e1e43958231d"
CALENDAR = "79a42128c1630dea3efffc836863e3399920fa119486b19eaf7f9dbd2af6c571"
SOURCES = [DAILY_PIN, WINDOWS, SCOPE, PRIMARY, PAIRED, INDICATORS, NOTICES, EXERCISE, CALENDAR, ALIGNMENT,
           GRID, POPULATION, MATRIX, PROFILE, DATED]
CHECKS = ("rate", "capital", "quoted_zero", "identity")
PROOF = "69c1a4fc25c4e12f53637bb4ab76ba1952cc9b8c435119d232f72ec770cba260"


def dated_check(raw, pair, item, notices):
    """Current facts and evidence clocks. A diagnostic explanation can leave another field open."""
    day, label, code, group, _, qty, floating, total, price, rate, cap, whole = raw
    require(group == "case" and qty > 0 and all((r["day"], r["code"], r["group"]) == (day, code, group)
                                              for r in (pair, item))
            and label == pair["label"] == item["kind"] and pair["first_fits4"] == item["rate"]
            and pair["price"] and pair["zero_original"] == (rate == 0), "Changed daily field controls")
    data = dict(rate=not item["rate"], capital=not item["daily_market"], quoted_zero=rate == 0,
                identity=label == "renumbered", invalid=label == "invalid")
    require(any(data.values()) and (floating > total) == data["invalid"]
            and item["rate"] == rate_match(qty, rate, floating), "Wrong daily flags")
    clock = None
    effect = None
    if code == "002563.SZ":
        clock = notices["63850640"]["published"]
        require(clock == "20140416" <= day <= "20150311" and floating == total == 670000000
                and rate_match(qty, rate, 70000000) and not market_match(price*10000, 70000000, cap)
                and item["daily_market"] and pair["within_rate"] and pair["shares"],
                "Different restriction, printed rate or implied capitalization")
        effect = "restriction"
    elif code == "002862.SZ":
        initial = notices["1207851921"]["published"]
        revised = notices["1208196082"]["published"]
        require(initial == "20200523" < "20200529" < day and revised == "20200819" and item["factor_ten"]
                and total == 10*120000000 and pair["within_rate"] and pair["shares"], "Different unit hypothesis")
        if floating == 10*64335450:
            clock, effect = initial, "distribution"
            require(day < revised, "Late use of initial statement")
        else:
            clock, effect = revised, "reclassification"
            require(floating == 10*113250000 and day >= clock, "Unknown change to share classes")
        require(rate_match(qty, rate, floating//10) and market_match(price*10000, floating//10, cap)
                and market_match(price*10000, total//10, whole), "Tenfold hypothesis does not balance")
    elif data["invalid"]:
        require(code == CODE and NOTICE < LISTING <= day < REFRESH and floating == FINAL and total == ORIGINAL
                and item["rate"] and item["daily_market"] and pair["same_rate"] and pair["shares"],
                "Unrelated indicator conflict")
        clock, effect = NOTICE, "exercise"
    elif data["quoted_zero"]:
        require(pair["shares"] and item["rate"] and pair["within_rate"], "Inconsistent displayed zero")
        effect = "zero_both" if pair["zero"] else "zero_one"
    elif data["identity"]:
        require(day == "20131114" and code == "000022.SZ" and pair["within_rate"] and pair["shares"]
                and item["rate"] and item["daily_market"], "Unverified historical symbol")
        effect = "master_only"
    elif not pair["within_rate"]:
        effect = "rate_disagreement" if data["rate"] else "external_disagreement"
    else:
        require(code == "000901.SZ" and day < "20100402" and item["within_fen"] and item["rate"],
                "Unclassified discrepancy")
        effect = "warm_up"
    return dict(day=day, historical=code, issue=effect, flags=data, published=clock, agreement=pair["within_rate"],
                volumes=pair["shares"], second_fits=pair["second_fits4"], daily_clocks=not clock or clock < day,
                evidence=pin([pair, item]))


def controls_by_day(base, days, axis, states, flags, prior):
    require(pin(controls(days, axis, states, flags, prior["exceptions"])) == SCOPE,
            "Different historical controls")
    pairs, checked = pairing(base)
    other, meta = batches(base, pairs, checked)
    rows, verified = primary(base, pairs)
    ledger = load(base / AREA / "pairs", PAIRED)
    require(days == checked == verified and ledger == measure(rows, other, checked, meta), "Daily archive changed")
    indicators = load(base / AREA / "indicators", INDICATORS)
    notices = load(base / AREA / "notices", NOTICES)["disclosures"]["notices"]
    event = exercise(base / DEFAULT.name, base / ADDITIONS.name)
    require(event["sessions_sha256"] == CALENDAR and event["inputs_sha256"] == EXERCISE
            and event["document_set"] == "dca52a1d0ab83927ef1ef75b3670bc5a3707479372e53475d35a5c3d7b3e8aa3"
            and event["turnover_matches"] == {"reported_float": 15, "old_denominator": 0, "subtract_lock": 0},
            "Exercise evidence changed")
    current = {}
    for raw, pair, item in zip(rows, ledger["records"], indicators["records"], strict=True):
        require(raw[:4] == [item["day"], item["kind"], item["code"], item["group"]], "Different case control")
        if raw[3] == "case":
            key = raw[0], raw[2]
            require(key not in current, "Duplicate source")
            current[key] = dated_check(raw, pair, item, notices)
    ordered = []
    for d, master, state, bits in prior["exceptions"]:
        if (label := kind(state, bits)):
            code = exchange_symbol(master, d)
            row = current.pop((d, code))
            ordered.append(dict(row, issuer=master, category=label))
    require(len(ordered) == len(pairs) == 367 and not current, "Incomplete daily observations")
    return ordered


def attribution(issues, positions, cutoff, width):
    """A prior rate can still enter. A past capitalization alone cannot enter as today's capitalization."""
    end = positions[cutoff]
    proof = []
    for k, row in issues:
        age = end - positions[row["day"]]
        if 0 <= age < width:
            clock = row["published"]
            proof.append(dict(index=k, age=age, at_cutoff=not clock or clock < cutoff))
    return proof


def fields(trace, daily):
    found = set()
    labels = set()
    for link in trace:
        record = daily[link["index"]]
        labels.add(record["issue"])
        found.update(k for k, v in record["flags"].items() if v)
        if not record["agreement"]:
            found.add("other_rate")
        if not record["volumes"]:
            found.add("different_volume")
        if record["published"]:
            found.add("notice_visible" if link["at_cutoff"] else "notice_unavailable")
            if not record["daily_clocks"]:
                found.add("notice_same_day")
        if link["age"] == 0:
            found.add("today")
            if record["flags"]["capital"]:
                found.add("capital_today")
            if record["issue"] == "restriction":
                found.add("restriction_today")
            if record["issue"] == "exercise":
                found.add("exercise_today")
    if "capital" in found and "capital_today" not in found:
        found.add("past_capital_only")
    if found & {"capital", "rate"} == {"capital"}:
        found.add("no_local_rate_failure")
    return sorted(found), sorted(labels)


def fiscal_controls(base, entries, matrix):
    bank = load(base / MISSING / "documentary_dates", DATED)
    originals, notes = [keyed(bank[tag], "code", "cutoff") for tag in ("originals", "retrospective")]
    review = {}
    for i in np.flatnonzero(matrix["earnings/still_missing"]):
        code, cutoff = key = tuple(entries[i][:2])
        row = originals.pop(key)
        note = notes.pop(key)
        terms = documents(row, cutoff)
        require(bool(terms) == matrix["earnings/documentary"][i] and bool(note["cautions"]) ==
                matrix["earnings/caution"][i] and note["normal_quoted"] == matrix["cutoff/normal_quoted"][i],
                "Incorrect financial classification")
        if terms:
            require(row["status"] == "documentary_only" and
                    roles(terms["current"]["period"]) == {k: v["period"] for k, v in terms.items()},
                    "Different documentary periods")
            status = "documentary_caution" if note["cautions"] else "documentary"
        else:
            status = note["mode"]
            require(row["status"] == "annual_unavailable" and status in ("annual_later", "annual_same_day"),
                    "Wrong annual clock")
        review[key] = dict(status=status, roles=len(terms), source=pin(row))
    require(len(review) == 240 and not originals and not notes, "Incomplete documentary coverage")
    return review


def profile(records, daily):
    result = {}
    for name in ("all", "normal"):
        group = [r for r in records if name == "all" or r["normal"]]
        total = Counter()
        clocks, outcomes, statuses, link_counts = (Counter() for _ in range(4))
        by_indicator = {key: Counter() for key in ("20", "250")}
        for row in group:
            flags, reasons = set(row["checks"]), set(row["reasons"])
            fiscal = row["fiscal"]
            if fiscal:
                total["income"] += 1
                statuses[fiscal["status"]] += 1
                total["roles"] += fiscal["roles"]
            if row["missing"]:
                total.update(["prelisting"])
                total["slots"] += row["missing"]
            if row["positive"] and flags & set(CHECKS):
                total["open"] += 1
            if row["missing"] or (fiscal and not fiscal["roles"]):
                total["structural"] += 1
            if row["clock"]["cutoff_issuer"]:
                total["union"] += 1
            if "invalid" in flags:
                total["invalid"] += 1
            if row["trace"]:
                total["review"] += 1
                total["with_prior_capital_alone"] += int(flags & set(CHECKS) == {"capital"} and "capital_today" not in flags)
                total["no_other_issue_than_capital"] += int(
                    flags & set(CHECKS) == {"capital"} and not flags & {"capital_today", "other_rate"})
                outcomes.update(reasons)
                total["notice_after_daily_only"] += int("notice_same_day" in flags and "notice_unavailable" not in flags)
                for width in (20, 250):
                    links = [v for v in row["trace"] if v["age"] < width]
                    observed, _ = fields(links, daily)
                    by_indicator[str(width)].update(observed)
                    link_counts[str(width)] += len(links)
            clocks.update(k for k, v in row["clock"].items() if v)
        result[name] = dict(summary=total, overall=clocks, income=statuses, causes=outcomes, width=by_indicator,
                            links=link_counts)
    return result


def inspect(base):
    days, axis, states, flags, original = masks(base)
    daily = controls_by_day(base, days, axis, states, flags, original)
    require(pin(daily) == "ec6bd4dc1855a3de5dd8b00450ad6b987d7237e5cd420f0ecf35a28bab410abb",
            "Different dated controls")
    entries = grid(base)["entries"]
    matrix, _ = profiles(base, entries)
    cuts, opened, groups = calendar(days, axis, states)
    positions = {d: i for i, d in enumerate(days)}
    order = np.nonzero(groups["mature"])
    starts = np.maximum(0, 250 - (cuts[order[0]] - opened[order[1]] + 1))
    require(all(axis[j][0] == r[0] and days[cuts[i]] == r[1] for i, j, r in zip(*order, entries, strict=True))
            and np.array_equal(starts > 0, matrix["250/cutoff_issuer/prelisting"]),
            "Changed mature observations or prelisting history")
    require(all(opened[j] == bisect_left(days, r[1]) for j, r in enumerate(axis)), "Different first sessions")
    codes = defaultdict(list)
    for j, r in enumerate(daily):
        codes[r["issuer"]].append((j, r))
    clocks = {m: counters(matrix, m) for m in ("original", "daily_issuer", "cutoff_issuer")}
    fiscal = fiscal_controls(base, entries, matrix)
    checks = load(base / AREA / "neighbors", ALIGNMENT)["windows"]
    rates = {(r["width"], r["issuer"], r["stop"]): [(e["day"], e["code"], e["age"]) for e in r["events"]]
             for r in checks}
    require(len(rates) == len(checks) == 185, "Missing historical rate links")
    records = []
    for i, entry in enumerate(entries):
        code, cutoff = entry[:2]
        inputs = attribution(codes.get(code, []), positions, cutoff, 250)
        union = {k: bool(v["with_objections"][i]) for k, v in clocks.items()}
        proof = fiscal.pop((code, cutoff), None)
        labels, causes = fields(inputs, daily)
        for width in (20, 250):
            used = [l for l in inputs if l["age"] < width]
            observed, _ = fields(used, daily)
            expected = [(r["day"], r["historical"], v["age"]) for v in used
                        if (r := daily[v["index"]])["flags"]["rate"]]
            require(expected == rates.pop((width, code, cutoff), []) and
                    all((k in observed) == matrix[f"{width}/observations/{k}"][i] for k in CHECKS)
                    and ("invalid" in observed) == matrix[f"{width}/cutoff_issuer/invalid"][i],
                    "Discrepancy use differs from the original windows")
        if not inputs and not any(union.values()):
            continue
        records.append(dict(code=code, cutoff=cutoff, normal=bool(matrix["cutoff/normal_quoted"][i]),
                            positive=bool(matrix["250/cutoff_issuer/with_positive"][i]), missing=int(starts[i]),
                            fiscal=proof, clock=union, checks=labels, reasons=causes, trace=inputs))
    require(not fiscal and not rates and all(not v["missing"] or not v["trace"] for v in records),
            "Missing observations or overlapping prelisting and field issues")
    totals = profile(records, daily)
    return dict(inputs=SOURCES, daily=daily, records=records, totals=totals, groups=breakdown(records, daily),
                **SAFETY)


def segment(entry):
    """Disjoint categories for the original normal quoted group alone. Keep the other states separate."""
    require(entry["normal"] and entry["clock"]["cutoff_issuer"], "Outside the registered exception group")
    flags, reasons = set(entry["checks"]), set(entry["reasons"])
    family = []
    if entry["missing"]:
        family.append("before_listing")
    if entry["fiscal"]:
        family.append(entry["fiscal"]["status"])
    if "other_rate" in flags:
        require(reasons <= {"rate_disagreement", "external_disagreement"}, "Different conflict in history")
        family.append("distributors")
    for issue, category in [(("exercise",), "exercise"), (("distribution", "reclassification"), "scale"),
                            (("restriction",), "restriction"), (("zero_both", "zero_one"), "displayed_zero"),
                            (("master_only",), "historical_code")]:
        if reasons.intersection(issue):
            family.append(category)
    require(len(family) == 1, "New overlap or missing source issue")
    return family[0]


def breakdown(rows, daily):
    groups, by_case = {}, defaultdict(set)
    for r in rows:
        if not (r["normal"] and r["clock"]["cutoff_issuer"]):
            continue
        key = segment(r)
        group = groups.setdefault(key, Counter())
        group["months"] += 1
        group["today"] += int("today" in r["checks"])
        group["short"] += int(any(k["age"] < 20 for k in r["trace"]))
        for v in r["trace"]:
            index = v["index"]
            item = daily[index]
            group["uses"] += 1
            if index not in by_case[key]:
                group["days"] += 1
                group["quantity_differs"] += int(not item["volumes"])
                group["other_fits"] += int(item["second_fits"])
                by_case[key].add(index)
    require(sum(r["months"] for r in groups.values()) == 581, "Different normal quoted denominator")
    return groups


def explain(row, daily):
    """Return the observed input dates only. Exclude retrospective labels and amounts."""
    code, cutoff = row["code"], row["cutoff"]
    evidence = []
    for item in row["trace"]:
        source = daily[item["index"]]
        require(source["issuer"] == code and source["day"] <= cutoff and 0 <= item["age"] < 250
                and exchange_symbol(code, source["day"]) == source["historical"], "Unmatched period")
        stamp = source["published"]
        known = bool(stamp and stamp < cutoff)
        require(item["at_cutoff"] == (known or not stamp), "Unverified earlier filing")
        evidence.append(dict(day=source["day"], symbol=source["historical"], age=item["age"],
                             in_short=item["age"] < 20, on_cutoff=item["age"] == 0,
                             original_flags=source["flags"], rates_within_precision=source["agreement"],
                             same_volume=source["volumes"], earlier_notice=stamp if known else None))
    return dict(symbol=code, cutoff=cutoff, before_listing=row["missing"], missing_income=bool(row["fiscal"]),
                days=evidence, **SAFETY)


def report(base=DEFAULT.parent, *, save=False, symbol=None, cutoff=None):
    target = base / AREA / "field_uses"
    if symbol or cutoff:
        require(not save and symbol and cutoff and "20111230" <= cutoff <= "20201130", "Select one development key")
        packet = load(target, PROOF)
        matches = [r for r in packet["records"] if r["cutoff"] == cutoff and
                   symbol in (r["code"], exchange_symbol(r["code"], cutoff))]
        require(len(matches) == 1, "No unique observation in this exception register")
        return explain(matches[0], packet["daily"])
    packet = inspect(base)
    require(pin(packet) == PROOF, "Changed use of dated inputs")
    if save:
        persist(target, packet)
    return dict(proof=PROOF, review=packet["groups"], totals=packet["totals"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--symbol")
    cli.add_argument("--cutoff")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
