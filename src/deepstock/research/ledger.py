"""Append-only, hash-chained trial ledger with per-hypothesis variant budgets.

Every evaluated variant is one row. Rows cannot be edited: each row stores the
SHA-256 of the previous row, and ``verify`` recomputes the chain. The total
trial count feeds the deflated Sharpe ratio.

One-shot holdout: a hypothesis's development ends with exactly one
``freeze`` row naming the frozen variant and the policy file's SHA-256. The
single ``holdout`` row must follow it with the same variant and hash. After
the freeze no development row is accepted for that hypothesis, and after the
holdout nothing but ``post_cutoff`` validation rows is accepted.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

REQUIRED = ("hypothesis", "variant", "stage", "policy_id", "data_versions", "code_commit", "result")
STAGES = ("stage1", "secondary", "ai", "freeze", "holdout", "post_cutoff")
DEVELOPMENT_STAGES = ("stage1", "secondary", "ai")
GENESIS = "0" * 64


class LedgerError(ValueError):
    pass


def _canonical(record: dict) -> str:
    return json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str)


def _rows(path: Path) -> list[dict]:
    if not Path(path).exists():
        return []
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def verify(path: Path) -> list[dict]:
    """Return the rows if the hash chain is intact, otherwise raise LedgerError."""
    previous = GENESIS
    rows = _rows(path)
    for index, row in enumerate(rows):
        body = {k: v for k, v in row.items() if k != "row_sha256"}
        if body.get("previous_sha256") != previous:
            raise LedgerError(f"Ledger chain broken at row {index}")
        digest = hashlib.sha256(_canonical(body).encode("utf-8")).hexdigest()
        if digest != row.get("row_sha256"):
            raise LedgerError(f"Ledger row {index} was modified")
        previous = digest
    return rows


def variants_used(rows: list[dict], hypothesis: str) -> set[str]:
    return {r["variant"] for r in rows if r["hypothesis"] == hypothesis}


def append(path: Path, record: dict, *, budgets: dict[str, int], amendments: dict[str, dict] | None = None,
           now: datetime | None = None) -> dict:
    """Append one trial after checking fields and the hypothesis's variant budget.

    A new variant beyond the budget is refused unless ``record['amendment_id']``
    names an amendment recorded (before the data were seen) in ``amendments``.
    Re-running an existing variant (for example on the holdout) is allowed and
    still adds a row.
    """
    missing = [k for k in REQUIRED if k not in record]
    if missing:
        raise LedgerError(f"Trial record lacks {missing}")
    hypothesis = record["hypothesis"]
    if hypothesis not in budgets:
        raise LedgerError(f"Hypothesis {hypothesis} is not preregistered")
    if record["stage"] not in STAGES:
        raise LedgerError(f"Unknown stage {record['stage']!r}")
    rows = verify(path)
    _check_holdout_rules(rows, record)
    used = variants_used(rows, hypothesis)
    if record["variant"] not in used and len(used) >= budgets[hypothesis]:
        amendment = (amendments or {}).get(record.get("amendment_id", ""))
        if not amendment or amendment.get("hypothesis") != hypothesis:
            raise LedgerError(f"Variant budget for {hypothesis} exhausted ({budgets[hypothesis]}); amendment required")
    body = dict(record)
    body["recorded_at_utc"] = (now or datetime.now(timezone.utc)).isoformat()
    body["sequence"] = len(rows)
    body["previous_sha256"] = rows[-1]["row_sha256"] if rows else GENESIS
    body["row_sha256"] = hashlib.sha256(_canonical(body).encode("utf-8")).hexdigest()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(_canonical(body) + "\n")
    return body


def _check_holdout_rules(rows: list[dict], record: dict) -> None:
    mine = [r for r in rows if r["hypothesis"] == record["hypothesis"]]
    freezes = [r for r in mine if r["stage"] == "freeze"]
    holdouts = [r for r in mine if r["stage"] == "holdout"]
    stage = record["stage"]
    if holdouts and stage != "post_cutoff":
        raise LedgerError(f"Holdout already run for {record['hypothesis']}; only post_cutoff rows may follow")
    if freezes and stage in DEVELOPMENT_STAGES + ("freeze",):
        raise LedgerError(f"{record['hypothesis']} is frozen; development rows and re-freezing are refused")
    if stage in ("freeze", "holdout") and not str(record.get("policy_sha256", "")).strip():
        raise LedgerError(f"{stage} rows need policy_sha256")
    if stage == "freeze" and record["variant"] not in variants_used(rows, record["hypothesis"]):
        raise LedgerError("Only a variant evaluated in development can be frozen")
    if stage == "holdout":
        if not freezes:
            raise LedgerError(f"Holdout for {record['hypothesis']} needs a prior freeze row")
        frozen = freezes[0]
        if record["variant"] != frozen["variant"] or record["policy_sha256"] != frozen["policy_sha256"]:
            raise LedgerError("Holdout must use the frozen variant and policy hash")


def trial_count(path: Path) -> int:
    """Distinct (hypothesis, variant) pairs: the trial count for deflation."""
    return len({(r["hypothesis"], r["variant"]) for r in verify(path)})
