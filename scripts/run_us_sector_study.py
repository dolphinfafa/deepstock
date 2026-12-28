"""Single US ETF development trial, offline on the licensed quantitative computer.

Default verifies the existing local result. Only --run can create a new trial.
No date override, parameter search, holdout, operational outputs or broker calls.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from itertools import combinations
import json

import numpy as np

from deepstock.data.store import ROOT, digest
from deepstock.research import ledger
from deepstock.research.portfolio import etf_comparison as compare
from deepstock.research.portfolio.costs import USCost
from deepstock.research.portfolio.etf_execution import simulate_etfs
from deepstock.research.portfolio.execution import ExecConfig
from deepstock.research.provenance import git
from deepstock.strategies.us.sector_rotation import leadership, matched_random, equal_targets
from scripts import prepare_us_sector_panel as admission

REVIEW = "6fc9b1564aca2e9303b13cd2cca99c9200d161d0"
ADMISSION_SHA = "0ae2c22d26f7bd62b19b2d63a0f35134748eae32e10f203254a5a6bbb4aab8e2"
OUTPUT = admission.BASE / "development-trial"
LEDGER = admission.BASE / "trials.jsonl"
NAMES = ("rotation", "equal", "spy")


def run_book(panel, actions, rows, spec, selections, case):
    rules = spec["execution"]
    model = USCost()
    if any(rules[k] != value for k, value in asdict(model).items()):
        raise ValueError("US fee assumptions drifted")
    if case not in spec["gates"]["positive_cagr_edge_vs_both"]:
        raise ValueError("Unregistered cost or settlement case")
    tier = "stress" if case in ("stress", "delayed_stress") else "base"
    cfg = ExecConfig(capital=rules["capital"], lot=rules["lot"], tier=tier, max_retry_sessions=1,
                     capacity_fraction=rules["cap_prior_volume"], sizing_cost_buffer=rules["cost_buffer"])
    child = spec["child_only"]
    sale = "child_delayed_sale" if case == "delayed_stress" else "child_sale"
    return simulate_etfs(panel, equal_targets(rows[:-1], selections, len(panel.symbols)), cfg, model,
                         end=rows[-1] + 1, actions=actions,
                         child_exits={child: date.fromisoformat(spec["distributions"][sale])},
                         fraction_prices={child: Decimal(100 if case == "high_fraction" else 0)})


def details(result):
    """The full evidence stays on the licensed host."""
    book = result.account
    return dict(nav=book.nav.tolist(), cash=book.cash.tolist(), receivable=result.receivables.tolist(),
                daily_dates=[str(d) for d in book.nav.index.date], transfers=result.transfers,
                open_nav=result.boundaries.tolist(), open_dates=[str(d) for d in result.boundaries.index.date],
                fills=book.trades.to_dict("records"), expired=book.blocked.to_dict("records"))


def evaluate(panel, actions, factors, rows, spec, *, trial_count, progress=None):
    picks = leadership(panel, rows[:-1], spec)
    population = tuple(panel.symbols.get_loc(s) for s in spec["universe"])
    spy = (panel.symbols.get_loc(spec["reference"]),)
    groups = dict(rotation=picks, equal=[population] * len(picks), spy=[spy] * len(picks))
    cases, private = {}, {}
    for case in spec["gates"]["positive_cagr_edge_vs_both"]:
        cases[case], private[case] = {}, {}
        for name, selections in groups.items():
            result = run_book(panel, actions, rows, spec, selections, case)
            cases[case][name] = compare.account_summary(result)
            private[case][name] = details(result)
            if (case, name) == ("base", "rotation"):
                rotation = result
            if (case, name) == ("base", "equal"):
                equal = result
    primary = compare.primary_test(rotation, equal, spec["gates"]["hac_lags"])
    diag = compare.diagnostics(rotation, equal, factors, trial_count)
    reference = equal.periods().to_numpy()

    def statistic(selections):
        result = run_book(panel, actions, rows, spec, selections, "base")
        if not result.boundaries.index.equals(equal.boundaries.index):
            raise ValueError("Unmatched null periods")
        return float(12 * np.mean(result.periods().to_numpy() - reference))

    controls = spec["controls"]
    rng = np.random.default_rng(controls["seed"])
    draws = []
    for i in range(controls["draws"]):
        draws.append(statistic(matched_random(picks, population, rng)))
        if progress and (i + 1) % 100 == 0:
            progress(i + 1)
    fixed = [statistic([basket] * len(picks)) for basket in combinations(population, spec["signal"]["size"])]
    if len(fixed) != controls["static_three_diagnostic"] or not np.isfinite(fixed).all():
        raise ValueError("Incomplete fixed-basket comparison")
    diag["static_triples"] = dict(count=len(fixed), median=float(np.median(fixed)),
                                  beaten=sum(x < primary["arithmetic_excess_pa"] for x in fixed))
    outcome = compare.decision(cases, primary, draws, spec)
    return (dict(comparisons=cases, primary=primary, diagnostics=diag, **outcome),
            dict(books=private, decisions=picks, matched_scores=draws, static_scores=fixed))


def admission_check():
    git(ROOT, "merge-base", "--is-ancestor", REVIEW, "HEAD", check=True)
    expected = admission.pinned(admission.DOCS / "us-sector-admission-20261228.json", ADMISSION_SHA)
    actual, *inputs = admission.prepare()
    if (actual != expected or digest(admission.RECEIPT) != ADMISSION_SHA
            or not actual["checks_passed"] or actual["input_exclusions"]):
        raise ValueError("Study inputs differ from the reviewed admission")
    return actual, inputs


def claim_trial(path, output):
    if ledger.verify(path) or output.exists():
        raise ledger.LedgerError("Existing or interrupted trial. Verify evidence before proceeding.")
    output.mkdir(exist_ok=False)


def run():
    spec = admission.policy()
    if LEDGER.exists() or OUTPUT.exists():
        raise ledger.LedgerError("Existing or interrupted trial. No duplicate run.")
    head = admission.clean_head()
    receipt, inputs = admission_check()
    claim_trial(LEDGER, OUTPUT)
    row = dict(hypothesis=spec["hypothesis"], variant=spec["variant"], stage="stage1",
               policy_id=spec["policy_id"], policy_sha256=admission.POLICY_SHA,
               data_versions=receipt["data_versions"], code_commit=head,
               admission_sha256=ADMISSION_SHA, review_commit=REVIEW)
    admission.write_once(OUTPUT / "started.json", admission.encode(row))
    result, private = evaluate(*inputs, spec, trial_count=ledger.trial_count(LEDGER) + 1,
                               progress=lambda n: print("Matched controls completed", n, flush=True))
    if admission.clean_head() != head:
        raise ValueError("Revision changed during trial")
    path = OUTPUT / "evidence.json"
    admission.write_once(path, json.dumps(private, sort_keys=True, default=str, allow_nan=False).encode())
    row.update(result=result, evidence_sha256=digest(path))
    ledger.append(LEDGER, row, budgets={spec["hypothesis"]: spec["variant_budget"]})
    return verify()


def verify():
    spec = admission.policy()
    rows = ledger.verify(LEDGER)
    if len(rows) != 1 or ledger.trial_count(LEDGER) != 1:
        raise ledger.LedgerError("Expected one development trial")
    row = rows[0]
    started = json.loads((OUTPUT / "started.json").read_bytes())
    if (row["stage"] != "stage1" or row["policy_sha256"] != admission.POLICY_SHA
            or row["admission_sha256"] != ADMISSION_SHA or digest(admission.RECEIPT) != ADMISSION_SHA
            or row["evidence_sha256"] != digest(OUTPUT / "evidence.json")
            or row["review_commit"] != REVIEW or row["variant"] != spec["variant"]
            or row["hypothesis"] != spec["hypothesis"] or row["policy_id"] != spec["policy_id"]
            or any(row[k] != v for k, v in started.items())):
        raise ledger.LedgerError("Study evidence differs from its receipt")
    return row


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", help="Execute the sole registered trial")
    record = run() if parser.parse_args().run else verify()
    print(json.dumps({"verified": record["row_sha256"], "outcome": record["result"]["outcome"]}))
