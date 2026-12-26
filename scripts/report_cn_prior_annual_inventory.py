"""Fixed annual directory for the intervening fiscal year in each C1 comparison. Offline only."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from deepstock.data.store import write_json
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_documents import Y_ADDITIONAL, Y_EXISTING, YEARS, check_inputs
from scripts.cn_issuer_directory import catalog, inspect, metadata
from scripts.cn_prior_directory import FOLDER, directories
from scripts.cn_prior_sample import days, sample
from scripts.cn_public_reports import resolve
from scripts.report_cn_component_catalog import fits
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_interim_comparisons import check_entry, naming
from scripts.report_cn_prior_inventory import DIRECTORY, HISTORICAL, PAGES, retained
from scripts.report_cn_prior_sources import active
from scripts.report_cn_statement_evidence import require

ALL = "711b9bc098ce56b50cc1a2c263ee37a6a2f8285fe482ea4d9a89348b6298d136"
REUSED = "33c5ea2876894c7d7b4725cc07de4dd009b4f8f37256429006965008e854a1cb"
SPECIAL = "a1fce649c8f48392d2c8bd6fb228f13972ff19584f9e3d5f62d63f278d6776c5"
DATES = {("000912", "20131231", "20140825"), ("600249", "20121231", "20130817"),
         ("600677", "20181231", "20200121"), ("600691", "20121231", "20131228")}


def annual(row):
    code, earlier, _, _, _, _, cutoff, *_ = row["item"]
    period = earlier[:4] + "1231"
    day, value, _, _ = active(row["intervening"][-1])
    require(period < day < cutoff and len(value) == 64 and not row["annual_comparison"], "Wrong annual status")
    return code[:6], period, day, value, cutoff


def selection(records, papers):
    last = defaultdict(set)
    for row in records:
        code, year, _, _, cutoff = annual(row)
        last[code, year].add(cutoff)
    dates = defaultdict(lambda: defaultdict(list))
    entries = {}
    for (code, period), ends in sorted(last.items()):
        for item in papers[code]:
            if metadata(item[:4]):
                continue
            day = check_entry(item[:4], code)
            if period < day < max(ends) and fits(item, period):
                require(item[1] not in entries, "Repeated annual path")
                dates[code, period][day].append(item[1])
                entries[item[1]] = [period, item]
    return dates, entries


def notices(base, missing, papers):
    require(missing == DATES, "Different issuer-day exceptions")
    totals, proofs = {}, {}
    for code, period, day in sorted(missing):
        directory = "additional" if code in ("600677", "600691") else "annual-days"
        rows, proof = inspect(catalog(base / FOLDER / directory), code, day, day, "")
        orgs = {str(r[5]) for r in papers[code]}
        require(len(orgs) == 1 and rows and all(str(r[5]) in orgs and not fits(r, period) for r in rows),
                "Different annual issuer or additional full annual")
        proofs.update(proof)
        totals[code] = len(rows)
    require(pin(proofs) == SPECIAL, "Different annual exception inventory")
    return totals


def inventory(base):
    records = sample(base)
    papers, checks = directories(base)
    require(pin(papers) == DIRECTORY and checks["pages"] == PAGES and checks["additional"] == HISTORICAL,
            "Different historical issuer register")
    dates, entries = selection(records, papers)
    require(len(dates) == 286 and len(entries) == 343, "Incomplete intervening annual list")
    all_items = {path: [p, r[0], r[4]] for path, (p, r) in entries.items()}
    roots = retained(base)
    reuse = {}
    for path in sorted(entries):
        found = resolve(path, roots)
        if found:
            reuse[path] = found[1]
    require(pin(all_items) == ALL and pin(reuse) == REUSED, "Changed public annual evidence")
    existing = {k: v for k, v in all_items.items() if k in reuse}
    new = {k: v for k, v in all_items.items() if k not in reuse}
    check_inputs(existing, Y_EXISTING)
    check_inputs(new, Y_ADDITIONAL)
    off, times = set(), Counter()
    for r in records:
        c, p, d, _, end = annual(r)
        visible = days(dates[c, p], d, end)
        if not visible["own"]:
            off.add((c, p, d))
        times["own_" + str(len(visible["own"]))] += 1
        times["later"] += bool(visible["revisions"])
        times["any_cancelled"] += any(naming(entries[s][1]) == "cancelled" for k in visible["dates"]
                                      for s in dates[c, p][k])
    stats = dict(periods=len(dates), records=len(entries), dates=times, separate=notices(base, off, papers),
                 titles=Counter(naming(v[1]) for v in entries.values()), server=len(existing), new=len(new),
                 kb=sum(v[2] for v in new.values()), metadata=ALL, receipts=REUSED, directory=SPECIAL,
                 strategy_input_approved=False, holdout_locked=True, returns_examined=False)
    return records, dates, entries, existing, new, stats


def report(base, save=False):
    _, _, _, old, new, result = inventory(base)
    if save:
        for version, data in ((Y_EXISTING, old), (Y_ADDITIONAL, new)):
            path = base / YEARS / "manifests" / (version + ".json")
            if not path.exists():
                write_json(path, data)
            require(pin(json.loads(path.read_bytes())) == version, "Changed annual descriptions")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.save), sort_keys=True))
