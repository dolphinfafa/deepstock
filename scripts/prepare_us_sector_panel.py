"""Create or verify the pinned development ETF panel on the licensed host. No scores."""
import argparse
import csv
from datetime import date, datetime
from decimal import Decimal
import gzip
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd

from deepstock.data.store import DataStore, ROOT, digest
from deepstock.research.portfolio.adapters.us import registered_frame, etf_panel
from deepstock.research.portfolio.book import month_end_rows
from deepstock.research.portfolio.panel import Panel
from deepstock.research.provenance import git, text_sha256
from scripts import report_sector_etf_inputs as inputs

BASE = Path("artifacts/research/us-sector-v1")
CSV = BASE / "funds.csv.gz"
PANEL = BASE / "development"
RECEIPT = BASE / "admission.json"
FACTORS = Path("artifacts/research/factors/french-20261208T150701Z/factors_daily.csv")
CONFIG = Path("config/us_sector_rotation_v1.json")
POLICY_SHA = "82dd9ee9ce994d38684977697f0ef3fa647838faef52cc050d1b0f4cedd0eb0e"
FREEZE = "dbb7b84dc93fdb94c864a29b4a6eb24f356c1e5b"
DOCS = Path("docs/research")
CHILD = "XLRE"


def pinned(path, sha):
    if text_sha256(path) != sha:
        raise ValueError(f"Changed study input {path.name}")
    return json.loads(path.read_bytes()) if path.suffix == ".json" else None


def policy():
    pinned(DOCS / "us-sector-protocol-20261228.md",
           "94306684fa8cc03093822677b632fe66c5121ed94a9e5de62245a747d81096db")
    return pinned(CONFIG, POLICY_SHA)


def clean_head():
    git(ROOT, "merge-base", "--is-ancestor", FREEZE, "HEAD", check=True)
    if git(ROOT, "status", "--porcelain", check=True).stdout:
        raise ValueError("Research requires a clean checkout")
    return git(ROOT, "rev-parse", "HEAD", check=True).stdout.strip()


def write_once(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != payload:
            raise ValueError(f"Refusing to overwrite {path.name}")
        return
    with path.open("xb") as f:
        f.write(payload)


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def factor_data(spec, expected):
    file = inputs.checked(FACTORS, spec["sources"]["french_daily"])
    with file.open(encoding="utf8") as f:
        records = [r for r in csv.DictReader(f) if spec["first_open"] <= r["date"] < spec["liquidate_open"]]
    data = pd.DataFrame(records).set_index("date").astype(float)
    if (list(data.index) != list(expected) or not np.isfinite(data.to_numpy()).all()
            or list(data) != ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF", "MOM"]
            or (data.abs() >= 1).any().any()):
        raise ValueError("Unexpected development factor panel")
    data.index = pd.to_datetime(data.index)
    return data


def slice_inputs(days, child_days, spec):
    """Filter by date before inspecting market values. Emit a deterministic local extract."""
    src = spec["sources"]
    sheet = inputs.checked(inputs.ISSUER, src["distributions"])
    actions = inputs.distributions(inputs.issuer_rows(sheet), set(days))
    for row in inputs.issuer_rows(sheet):
        if row.get("B") == CHILD:
            ex = datetime.strptime(row["D"], "%m/%d/%Y").date().isoformat()
            if spec["distributions"]["child_ex"] <= ex <= child_days[-1]:
                raise ValueError("Unmodeled child distribution")
    manifest = inputs.checked(inputs.BENCHMARKS / "manifest.json", src["benchmark_manifest"])
    hashes = {r["symbol"]: r["sha256"] for r in json.loads(manifest.read_bytes())["records"]}
    buf = io.StringIO()
    keys = ["date", "symbol", "open", "high", "low", "close", "volume", "turnover",
            "adjusted_open", "adjusted_close", "units", "payable", "child"]
    writer = csv.DictWriter(buf, fieldnames=keys, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for symbol in (*inputs.FUNDS, CHILD):
        allowed = set(child_days if symbol == CHILD else days)
        file = inputs.checked(inputs.BENCHMARKS / "prices" / f"{symbol}.csv.gz", hashes[symbol])
        with gzip.open(file, "rt", encoding="utf8") as f:
            for row in csv.DictReader(f):
                day = row["date"]
                if day not in allowed:
                    continue
                if symbol != row["symbol"]:
                    raise ValueError("Wrong ETF identity")
                if symbol == CHILD and not 0 < Decimal(row["high"]) < 100:
                    raise ValueError("Child settlement sensitivity does not cover the observed range")
                key = (symbol, day)
                if key in actions:
                    pay, amount = actions[key]
                    row.update(payable=pay, units=str(amount), child=CHILD if key == inputs.IN_KIND else "")
                writer.writerow(row)
    return gzip.compress(buf.getvalue().encode(), mtime=0), actions


def check_roundtrip(built, stored):
    if (not built.dates.equals(stored.dates) or not built.symbols.equals(stored.symbols)
            or built.fields.keys() != stored.fields.keys()
            or any(not np.array_equal(a, stored[name], equal_nan=True) for name, a in built.fields.items())
            or any(not getattr(built, k).equals(getattr(stored, k)) for k in ("board", "delist_date", "list_date"))
            or any(stored.manifest.get(k) != v for k, v in built.manifest.items())):
        raise ValueError("Unexpected panel round trip")


def prepare(*, create=False):
    head = clean_head()
    spec = policy()
    platform = pinned(DOCS / "us-sector-platform-20261228.json",
                      "7de90dcb43b794c9a79f2ead64ffb6e81902582d29d9678d5b310d7424dedd03")
    if not all(check["passed"] for check in platform.values()):
        raise ValueError("Incomplete framework validation")
    expected = pinned(DOCS / "us-sector-inputs-20261228.json",
                      "5a5fb51241ee7ce39be917b552ff59dcd6196a9352cf66b6b5f16df66408ebda")
    if inputs.report() != expected:
        raise ValueError("Distribution and price checks differ from input review")
    days, _ = inputs.calendar()
    child_days = [d for d in days if "2016-09-16" <= d <= spec["distributions"]["child_delayed_sale"]]
    if (days[0] != spec["warmup"] or days[-1] != spec["cutoff"]
            or list(inputs.FUNDS) != [*spec["universe"], spec["reference"]]):
        raise ValueError("Unregistered scope")
    payload, raw_actions = slice_inputs(days, child_days, spec)
    stored = json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else None
    if stored is None:
        if not create:
            raise ValueError("No admission receipt")
        write_once(CSV, payload)
        registered = DataStore().import_file(CSV, dict(
            provider="Norgate", market="US", origin="derived_provider_export", restricted=True,
            endpoint="sector_etf_development_v1", timezone="America/New_York",
            volume_unit="shares", amount_unit="USD", padding="NONE",
            adjustment="raw_NONE_and_TOTALRETURN", distribution_provider="State Street",
            sources=spec["sources"], policy=POLICY_SHA))
        version = registered["id"]
    else:
        version = stored["version"]
    if CSV.read_bytes() != payload:
        raise ValueError("Source slice mismatch")
    frame = registered_frame(CSV, version)
    sources = {"dataset": version, "policy": POLICY_SHA, **spec["sources"]}
    built, actions = etf_panel(frame, days, inputs.FUNDS, CHILD, child_days, sources)
    observed = {(a.symbol, a.ex.isoformat()): (a.payable.isoformat(), a.per_share) for a in actions}
    kind = [a for a in actions if a.child]
    if (observed != raw_actions or len(kind) != 1 or kind[0].child != CHILD or kind[0].symbol != "XLF"
            or kind[0].ex.isoformat() != spec["distributions"]["child_ex"]
            or kind[0].payable.isoformat() != spec["distributions"]["child_pay"]):
        raise ValueError("Unexpected distribution conversion")
    if stored is None and not PANEL.with_suffix(".npz").exists():
        built.save(PANEL)
    panel = Panel.load(PANEL)
    check_roundtrip(built, panel)
    rows = month_end_rows(panel.dates, start=spec["signal_start"])
    if (len(rows) != spec["intervals"] + 1 or days[rows[0]] != spec["signal_start"]
            or days[rows[0] + 1] != spec["first_open"] or days[rows[-1] + 1] != spec["liquidate_open"]):
        raise ValueError("Unexpected opening interval")
    cfg = spec["execution"]
    capacity = panel["volume"][rows, :-1] * panel["close"][rows, :-1] * cfg["cap_prior_volume"]
    if not (capacity >= cfg["capital"]).all():
        raise ValueError("Insufficient prior capacity for reference capital")
    factors = factor_data(spec, days[rows[0] + 1:rows[-1] + 1])
    result = dict(policy=POLICY_SHA, freeze=FREEZE, revision=head if stored is None else stored["revision"],
                  version=version, panel=digest(PANEL.with_suffix(".npz")), extract=digest(CSV),
                  data_versions=sources, input_exclusions=[], daily_rows=len(frame),
                  child_sessions=len(child_days), actions=len(actions), sessions=len(days),
                  decisions=len(rows) - 1, factor_sessions=len(factors), initial_capacity_pass=True,
                  scope="US ETF development only", checks_passed=True, returns_computed=False)
    if clean_head() != head:
        raise ValueError("Code changed during admission")
    if stored is None:
        write_once(RECEIPT, encode(result))
    elif result != stored:
        raise ValueError("Admission receipt mismatch")
    return result, panel, actions, factors, rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", action="store_true")
    print(encode(prepare(create=parser.parse_args().create)[0]).decode())
