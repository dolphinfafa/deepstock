"""M3 week-6 kill tests (H1, H2, H3, H5) on the gated historical 8-K event set.

Runs on the Windows quantitative computer after the ``events`` and
``documents`` stages of ``scripts.build_sec_event_history``. Evidence only:
development window 2015-2024, no holdout rows, no signals, no orders.

    python -m scripts.run_sec_event_study ^
        --events artifacts/research/us_sec_event_history/events-lag<N>.csv.gz ^
        --prices <Norgate stock inventory folder> --benchmarks <benchmark folder> ^
        --factors artifacts/research/factors/french-<stamp>/factors_daily.csv

Each hypothesis's primary variant ``v1_horizon`` is evaluated once and
appended to the hash-chained trial ledger (stage ``stage1``) with the policy
hash, input hashes and the clean code commit. A second run of the same
hypothesis under the same policy hash is refused unless ``--rerun-reason`` is
given; the reason is recorded. H2 is not run while the documents stage is
incomplete. The week-6 decision is written only when all four hypotheses have
a complete Stage 1 evaluation.

Exit codes: 0 done, 4 refused (incomplete or ungated input, dirty tree,
duplicate run), 5 done but the week-6 decision is incomplete.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import re
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from deepstock.research import ledger
from deepstock.research.eventstudy import load_inventory_prices
from deepstock.research.provenance import git, lf_bytes, text_sha256
from deepstock.strategies.us.sec_events import study
from scripts.build_sec_event_history import load_document_text

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "config/us_sec_event_history_v1.json"
DEFAULT_HISTORY = ROOT / "artifacts/research/us_sec_event_history"
VARIANT = "v1_horizon"
LAG_AMENDMENT = ROOT / "config/us_sec_event_lag_calibration_a4.json"
PRICE_INVENTORY_STATUS = "captured_inventory_not_backtest_input"
PRICE_INVENTORY_MEMBERSHIP_STATUS = "required_scope_observed"
# Section 5.4, frozen before any historical return in the Dec 24 study.
POWER_MEMBERSHIP = "009dbb8ca1591269a0d03e628442a92e261ebe1a1ee1fe1be0f85256a7482557"
POWER_SHA256 = "a0f52d7ed757f168bee0e4ee2037b1e78e5c974413550f718331adc53ef27f6e"
POWER_MINIMUM = 225  # (3 * 0.045 / 0.009) ** 2, inclusive at twice stress cost


class Refused(ValueError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def clean_commit(root: Path = ROOT) -> str:
    """HEAD of a tree with no tracked changes; results from uncommitted code are refused."""
    dirty = git(root, "status", "--porcelain", "--untracked-files=no", check=True).stdout.strip()
    if dirty:
        raise Refused("Tracked files are modified; commit before running the study")
    return git(root, "rev-parse", "HEAD", check=True).stdout.strip()


def _json_default(value):
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if np.isnan(value) else float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()
    if isinstance(value, np.ndarray):
        return value.tolist()
    return str(value)


def load_factors(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, parse_dates=["date"]).set_index("date").sort_index()
    missing = {"RF", *study.FACTOR_COLUMNS}.difference(frame.columns)
    if missing:
        raise Refused(f"Factor file lacks {sorted(missing)}")
    return frame


def load_prices(folder: Path, benchmarks: Path, symbols) -> tuple[dict, list[str]]:
    if not (benchmarks / "prices" / "SPY.csv.gz").exists():
        raise Refused("Benchmark folder lacks prices/SPY.csv.gz")
    prices = load_inventory_prices(benchmarks, ["SPY"])
    present = sorted(s for s in set(symbols) if (folder / "prices" / f"{s}.csv.gz").exists())
    prices.update(load_inventory_prices(folder, present))
    return prices, sorted(set(symbols).difference(present))


def price_inventory_state(folder: Path, audit: dict) -> dict:
    """Admit the registered evidence inventory after checking its membership provenance.

    The generic ``backtest_admitted`` flag stays false. This study admits the
    inventory through its own policy only when the frozen manifest has the
    registered evidence status, no failures, and the same membership capture
    and source range as the gated events audit.
    """
    path = Path(folder) / "manifest.json"
    if not path.is_file():
        raise Refused("Price inventory manifest is missing")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    reasons = []
    if manifest.get("status") != PRICE_INVENTORY_STATUS:
        reasons.append(f"price inventory status is {manifest.get('status')!r}")
    if manifest.get("native_membership_status") != PRICE_INVENTORY_MEMBERSHIP_STATUS:
        reasons.append(f"price inventory membership status is {manifest.get('native_membership_status')!r}")
    if manifest.get("failures"):
        reasons.append(f"price inventory has {len(manifest['failures'])} failures")
    expected_version = audit.get("membership_capture_version")
    if not expected_version:
        reasons.append("events audit lacks the membership capture version")
    elif manifest.get("native_membership_capture_version") != expected_version:
        reasons.append("price inventory and events use different membership captures")
    for inventory_key, audit_key in (("source_start", "membership_source_start"),
                                     ("source_end", "membership_source_end")):
        if manifest.get(inventory_key) != audit.get(audit_key):
            reasons.append(f"price inventory {inventory_key} differs from the events audit")
    records = manifest.get("records")
    if not isinstance(records, list) or manifest.get("symbol_count") != len(records):
        reasons.append("price inventory record count is inconsistent")
        records = records if isinstance(records, list) else []
    ready = [record for record in records if record.get("status") == "ready"]
    unexpected_statuses = sorted({str(record.get("status")) for record in records
                                  if record.get("status") not in {"ready", "outside_verified_quote_lifetime"}})
    if unexpected_statuses:
        reasons.append(f"price inventory has unexpected record statuses {unexpected_statuses}")
    missing_files = []
    for record in ready:
        relative = Path(str(record.get("file") or "").replace("\\", "/"))
        if relative.is_absolute() or ".." in relative.parts or not (Path(folder) / relative).is_file():
            missing_files.append(record.get("symbol"))
    if missing_files:
        reasons.append(f"price inventory lacks {len(missing_files)} ready files")
    summary_path = Path(folder) / "summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.is_file() else {}
    if summary.get("manifest_sha256") and summary["manifest_sha256"] != sha256_file(path):
        reasons.append("price inventory summary does not match its manifest")
    if reasons:
        raise Refused("Price inventory admission failed: " + "; ".join(reasons))
    return {
        "status": manifest["status"],
        "membership_capture_version": manifest["native_membership_capture_version"],
        "membership_status": manifest["native_membership_status"],
        "source_start": manifest["source_start"],
        "source_end": manifest["source_end"],
        "symbol_count": len(records),
        "ready_securities": len(ready),
        "outside_verified_quote_lifetime": sum(
            record.get("status") == "outside_verified_quote_lifetime" for record in records),
        "missing_price_sessions": sum(record.get("quality", {}).get("missing_sessions", 0) for record in ready),
        "failures": 0,
        "generic_backtest_admitted": summary.get("backtest_admitted"),
        "manifest_sha256": sha256_file(path),
    }


HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")


def lag_amendment_state(audit: dict, path: Path = LAG_AMENDMENT) -> dict:
    """A4: the events file was built under the committed, owner-approved lag amendment with a verified replay record."""
    if not path.is_file():
        raise Refused("Amendment A4 file is missing")
    sha = text_sha256(path)  # LF-normalised: the committed blob's hash on any checkout
    reasons = []
    if audit.get("lag_amendment_id") != "A4" or audit.get("lag_amendment_sha256") != sha:
        reasons.append("events were not built under amendment A4 as committed")
    if not HEX40.fullmatch(str(audit.get("lag_amendment_commit") or "")):
        reasons.append("events audit lacks the A4 amendment commit")
    approval = audit.get("lag_amendment_owner_approval") or {}
    if audit.get("lag_amendment_status") != "approved_by_owner" or not all(
            approval.get(k) for k in ("date", "approved_by", "reference")):
        reasons.append("events audit lacks the owner approval of A4")
    live = audit.get("live_lag") or {}
    if live.get("amendment_id") != "A4" or live.get("status") != "calibrated":
        reasons.append("live lag was not calibrated under A4")
    if live.get("stop") is not False:
        reasons.append("events audit lacks a false A4 stop flag")
    if not isinstance(live.get("lag_minutes"), int) or not isinstance(audit.get("lag_minutes"), int) \
            or audit["lag_minutes"] < live["lag_minutes"]:
        reasons.append("events lag is missing or below the calibrated A4 lag")
    replay = audit.get("replay_record") or {}
    if not (HEX64.fullmatch(str(replay.get("sha256") or "")) and HEX64.fullmatch(str(replay.get("accession_set_sha256") or ""))
            and HEX40.fullmatch(str(replay.get("code_commit") or "")) and replay.get("file")
            and isinstance(replay.get("accession_count"), int)):
        reasons.append("events audit lacks the verified replay-record summary")
    if reasons:
        raise Refused("A4 audit check failed: " + "; ".join(reasons))
    return {"sha256": sha, "commit": audit["lag_amendment_commit"], "replay_record_sha256": replay["sha256"],
            "replay_accession_set_sha256": replay["accession_set_sha256"], "replay_code_commit": replay["code_commit"]}


def documents_state(history_root: Path) -> dict:
    path = history_root / "documents-manifest.json"
    if not path.exists():
        return {"complete": False, "reason": "documents stage not run"}
    manifest = json.loads(path.read_text(encoding="utf-8"))
    return {"complete": bool(manifest.get("complete")), "reason": "; ".join(manifest.get("incomplete_reasons") or []),
            "sha256": sha256_file(path)}


def prior_runs(ledger_path: Path, hypothesis: str, policy_sha: str) -> int:
    return sum(1 for row in ledger.verify(ledger_path)
               if row["hypothesis"] == hypothesis and row["variant"] == VARIANT and row["stage"] == "stage1"
               and row.get("policy_sha256") == policy_sha)


def power_state(history_root: Path, audit: dict, config: study.StudyConfig, dev_count: int) -> dict | None:
    """Bind the December classifications to their exact universe before reading prices."""
    if audit.get("membership_capture_version") != POWER_MEMBERSHIP:
        return None
    source = history_root / "power-20261224/power-counts.json"
    if not source.is_file() or sha256_file(source) != POWER_SHA256:
        raise Refused("Missing or changed pre-return power evidence for this membership capture")
    evidence = json.loads(source.read_bytes())
    block = evidence["results"].get(f"lag{audit.get('lag_minutes')}")
    if (not block or block["member_events_dev"] != dev_count or config.draws != 1000
            or evidence["membership"]["membership_capture_version"] != POWER_MEMBERSHIP
            or evidence["development_window"] != [config.dev_start.date().isoformat(), config.dev_end.date().isoformat()]
            or evidence["reads_prices"] is not False):
        raise Refused("Event count, lag, draws or development scope differs from the pre-return power evidence")
    rows = {r["hypothesis"]: r for r in block["rows"]}
    # Keep the original evidence key. Its 20% planning figure is not a bound
    # on selections against prior, embargoed EAR distributions.
    names = {"H1": "H1", "H2": "H2_abrupt_rule", "H3": "H3_upper_bound_20pct_of_2.02", "H5": "H5"}
    counts = {h: rows[label]["events"] for h, label in names.items()}
    return {"criteria": "section 5.4", "sha256": POWER_SHA256, "counts": counts,
            "h3_is_upper_bound": False, "h3_count_basis": "20pct_planning_estimate",
            "minimum_selected": POWER_MINIMUM,
            "descriptive_only": [h for h, n in counts.items() if n < POWER_MINIMUM]}


def run(args, code_commit: str | None = None) -> dict:
    policy_raw = lf_bytes(args.policy.read_bytes())  # same policy hash on CRLF (Windows) checkouts
    policy = json.loads(policy_raw)
    policy_sha = hashlib.sha256(policy_raw).hexdigest()
    if "m3" not in policy:
        raise Refused("Policy lacks the M3 amendment (A1)")
    code_commit = code_commit or clean_commit()
    config = study.StudyConfig.from_policy(policy, draws=args.draws)
    hypotheses = [h for h in args.hypotheses if h in study.WEEK6_HYPOTHESES]
    ledger_path = args.ledger or ROOT / policy["trial_ledger"]
    for hypothesis in hypotheses:
        if prior_runs(ledger_path, hypothesis, policy_sha) and not args.rerun_reason:
            raise Refused(f"{hypothesis} {VARIANT} already has a stage1 row under this policy; give --rerun-reason")

    try:
        events = study.load_events(args.events)
    except ValueError as error:
        raise Refused(str(error)) from error
    history_root = args.history_root or args.events.parent
    lag_amendment = lag_amendment_state(events.attrs["audit"])
    price_inventory = price_inventory_state(args.prices, events.attrs["audit"])
    dev = study.development_events(events, config)
    study.assert_development_only(dev, config)
    power = power_state(history_root, events.attrs["audit"], config, len(dev))
    prices, missing_symbols = load_prices(args.prices, args.benchmarks, dev["symbol"].dropna().unique())
    prices = study.window_prices(prices, config)
    factors = load_factors(args.factors).loc[:config.dev_end]
    documents = documents_state(history_root)
    data_versions = {
        "events": sha256_file(args.events),
        "events_audit": sha256_file(args.events.with_name(args.events.name.replace(".csv.gz", "-audit.json"))),
        "lag_amendment_a4": lag_amendment["sha256"],
        "replay_record": lag_amendment["replay_record_sha256"],
        **({"pre_return_power": power["sha256"]} if power else {}),
        "factors": sha256_file(args.factors),
        "spy": sha256_file(args.benchmarks / "prices" / "SPY.csv.gz"),
        **{f"{name}_manifest": sha256_file(folder / "manifest.json")
           for name, folder in (("prices", args.prices), ("benchmarks", args.benchmarks))
           if (folder / "manifest.json").exists()},
        **({"documents_manifest": documents["sha256"]} if "sha256" in documents else {}),
    }

    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    family = study.development_events(events, config)
    evaluations, selection, skipped = {}, {}, {}
    for hypothesis in hypotheses:
        if power and hypothesis in power["descriptive_only"]:
            skipped[hypothesis] = f"descriptive only per section 5.4 ({power['counts'][hypothesis]} events)"
            continue
        family_events = study.with_item(family, hypothesis)
        if hypothesis in ("H1", "H5"):
            selected = study.select_simple(family, hypothesis)
            selection[hypothesis] = {"candidates": int(len(selected)), "selected": int(len(selected))}
        elif hypothesis == "H2":
            if not documents["complete"]:
                skipped[hypothesis] = f"documents incomplete: {documents['reason']}"
                continue
            selected, selection[hypothesis] = study.select_h2(family, lambda acc: load_document_text(history_root, acc))
        else:
            selected, selection[hypothesis] = study.select_h3(family, prices, config.beta, config)
        selected, dropped = study.restrict_to_window(selected, prices["SPY"].index, config)
        selection[hypothesis]["dropped_outside_window"] = dropped
        if power and len(selected) < power["minimum_selected"]:
            skipped[hypothesis] = f"descriptive only per section 5.4 ({len(selected)} selected events)"
            continue
        if len(selected) < 30:
            skipped[hypothesis] = f"only {len(selected)} selected events (minimum 30)"
            continue
        evaluation = study.evaluate(hypothesis, selected, family_events, prices, factors, config)
        if power and evaluation["stage1"]["n_events"] < power["minimum_selected"]:
            evaluation["stage1"].update(complete=False, passes_before_family_control=False)
            evaluation["stage1"]["checks"]["power_after_attrition"] = False
        evaluation["selection"] = selection[hypothesis]
        evaluations[hypothesis] = evaluation
        study.run_study(selected, prices, config).to_csv(out / f"{hypothesis}-{VARIANT}-events.csv.gz", index=False)
        record = {"hypothesis": hypothesis, "variant": VARIANT, "stage": "stage1", "policy_id": policy["policy_id"],
                  "policy_sha256": policy_sha, "amendment_id": policy["m3"]["amendment_id"],
                  "data_versions": data_versions, "code_commit": code_commit,
                  "result": json.loads(json.dumps({"stage1": evaluation["stage1"], "null": evaluation["null"],
                                                   "calendar_time": evaluation["calendar_time"],
                                                   "terminal": evaluation["terminal"]},
                                                  default=_json_default)),
                  **({"rerun_reason": args.rerun_reason} if args.rerun_reason else {})}
        budgets = {name: spec["max_variants"] for name, spec in policy["hypotheses"].items()}
        ledger.append(ledger_path, record, budgets=budgets)

    complete = all(h in evaluations and evaluations[h]["stage1"]["complete"] for h in study.WEEK6_HYPOTHESES)
    decision = study.week6_decision(evaluations) if complete else {
        "decision": "incomplete", "missing": [h for h in study.WEEK6_HYPOTHESES
                                               if h not in evaluations or not evaluations[h]["stage1"]["complete"]]}
    report = {"policy_id": policy["policy_id"], "policy_sha256": policy_sha, "code_commit": code_commit,
              "written_at_utc": datetime.now(timezone.utc), "development_window": [config.dev_start, config.dev_end],
              "draws": config.draws, "data_versions": data_versions, "development_events": int(len(dev)),
              "price_inventory": price_inventory,
              "missing_price_symbols": missing_symbols, "selection": selection, "skipped": skipped, "power": power,
              "evaluations": evaluations, "week6": decision, "trial_count": ledger.trial_count(ledger_path)}
    (out / "report.json").write_text(json.dumps(report, indent=2, default=_json_default), encoding="utf-8")
    (out / "report.md").write_text(markdown(report), encoding="utf-8")
    return report


def _fmt(value, pattern="{:.4f}"):
    return "n/a" if value is None or (isinstance(value, float) and np.isnan(value)) else pattern.format(value)


def markdown(report: dict) -> str:
    lines = [f"# US SEC event history M3 week-6 report", "",
             f"Policy `{report['policy_id']}` sha256 `{report['policy_sha256'][:16]}`; code `{report['code_commit'][:10]}`; "
             f"development window {report['development_window'][0]:%Y-%m-%d} to {report['development_window'][1]:%Y-%m-%d}; "
             f"{report['draws']} pseudo-event draws; ledger trials {report['trial_count']}.", "",
             f"**Week-6 decision: {report['week6']['decision']}**", "",
             "| Hypothesis | Events | Net base mean | t | Gross | Hurdle | Null p | Cal. alpha t | Fold share | Stage 1 |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    family = report["week6"].get("family", {})
    for name, ev in report["evaluations"].items():
        s1 = ev["stage1"]
        verdict = "pass" if family.get(name, {}).get("passes") else "fail"
        if name not in family and s1["passes_before_family_control"]:
            verdict = "family review pending"
        lines.append(f"| {name} | {s1['n_events']} | {_fmt(s1['net_base']['mean'])} | {_fmt(s1['net_base']['t'], '{:.2f}')} | "
                     f"{_fmt(s1['gross']['mean'])} | {_fmt(s1['cost_hurdle'])} | {_fmt(ev['null'].get('empirical_p'), '{:.3f}')} | "
                     f"{_fmt(ev['calendar_time'].get('alpha_t'), '{:.2f}')} | {_fmt(s1['fold_sign_share'], '{:.2f}')} | "
                     f"{verdict} |")
    for name, reason in report["skipped"].items():
        lines.append(f"| {name} | skipped: {reason} | | | | | | | | |")
    lines += ["", "Selection:", ""]
    for name, info in report["selection"].items():
        shown = {k: v for k, v in info.items() if not k.endswith("_accessions")}
        lines.append(f"- {name}: " + ", ".join(f"{k} {v}" for k, v in shown.items()))
    lines += ["", "Terminal rule:", ""]
    for name, ev in report["evaluations"].items():
        terminal = ev["terminal"]
        last_close = terminal["last_close_stress"] or {}
        haircut = terminal["terminal_haircut_stress"] or {}
        lines.append(
            f"- {name}: {terminal['affected']} of {terminal['priced_events']} priced events "
            f"({terminal['affected_share']:.2%}); report both ways {terminal['report_both']}; "
            f"last-close stress mean {_fmt(last_close.get('mean'))}; "
            f"terminal-haircut stress mean {_fmt(haircut.get('mean'))}")
    inventory = report["price_inventory"]
    lines += ["", "Price inventory:", "",
              f"- status `{inventory['status']}`; membership capture `{inventory['membership_capture_version']}`; "
              f"{inventory['ready_securities']} ready securities; "
              f"{inventory['outside_verified_quote_lifetime']} outside verified quote lifetimes; "
              f"{inventory['missing_price_sessions']} missing sessions; generic backtest admitted "
              f"{inventory['generic_backtest_admitted']}."]
    lines += ["", "Failed checks:", ""]
    for name, ev in report["evaluations"].items():
        failed = [k for k, v in ev["stage1"]["checks"].items() if v is not True]
        lines.append(f"- {name}: {', '.join(failed) if failed else 'none'}")
    if report["missing_price_symbols"]:
        lines += ["", f"Symbols without a price file: {len(report['missing_price_symbols'])}."]
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--events", type=Path, required=True)
    parser.add_argument("--prices", type=Path, required=True, help="Norgate stock inventory folder (prices/<symbol>.csv.gz)")
    parser.add_argument("--benchmarks", type=Path, required=True, help="Benchmark folder with prices/SPY.csv.gz")
    parser.add_argument("--factors", type=Path, required=True, help="French factors_daily.csv")
    parser.add_argument("--history-root", type=Path)
    parser.add_argument("--policy", type=Path, default=POLICY)
    parser.add_argument("--ledger", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--hypotheses", nargs="+", default=list(study.WEEK6_HYPOTHESES))
    parser.add_argument("--draws", type=int)
    parser.add_argument("--rerun-reason")
    return parser


def main(argv=None, code_commit: str | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.out = args.out or DEFAULT_HISTORY / f"m3-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
    try:
        report = run(args, code_commit=code_commit)
    except Refused as error:
        print(json.dumps({"status": "refused", "reason": str(error)}))
        return 4
    print(json.dumps({"status": "done", "out": str(args.out), "week6": report["week6"]["decision"],
                      "skipped": report["skipped"]}, default=_json_default))
    return 0 if report["week6"]["decision"] != "incomplete" else 5


if __name__ == "__main__":
    sys.exit(main())
