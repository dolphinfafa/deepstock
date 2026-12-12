"""Run-day replay record of unparsed live filing headers (amendment A4).

The live pilot database is opened read-only and is never changed. Every
filing the live store marks ``unparsed`` is replayed exactly once from its
single retained header capture with the released parser. The record holds
the code commit, the ordered accession set and its hash, and each capture's
version and raw SHA-256. A record cannot carry its own hash, so the builder
writes a separate receipt and the events stage takes the expected hash as an
argument; the receipt is required. ``verify_replay_record`` re-checks the
structure and counters, exact coverage, one capture per accession, each
capture's provider, endpoint, status, exact header URL and hash in the data
store, and every replayed field.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3

from deepstock.data.disclosure_store import parse_utc
from deepstock.data.sec_edgar import header_url, parse_filing_header
from deepstock.data.store import DataStore, digest
from deepstock.strategies.us.sec_events import sessions

RECORD_KIND = "us_sec_event_live_header_replay"
RECORD_VERSION = 1
CAPTURE_PROVIDER = "SEC"
CAPTURE_ENDPOINT = "filing-index-headers"
ENTRY_KEYS = ("accession", "header_capture_version", "capture_raw_sha256", "captured_at_utc", "replay_status",
              "reasons", "form", "acceptance_raw", "items", "unknown_items", "filer_ciks", "header_url")
RECORD_KEYS = ("record", "version", "created_at_utc", "code_commit", "parser", "accession_count",
               "accession_set_sha256", "replayed_complete", "still_unparsed", "records")


class ReplayError(ValueError):
    """The replay record cannot be built or does not verify."""


def open_live_read_only(live_root: Path) -> sqlite3.Connection:
    path = (Path(live_root) / "events.sqlite3").resolve()
    if not path.is_file():
        raise ReplayError(f"Live database missing: {path}")
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)


def accession_set_sha256(accessions: list[str]) -> str:
    """Hash of the ordered accession set (sorted, newline separated)."""
    return hashlib.sha256("\n".join(sorted(accessions)).encode("utf-8")).hexdigest()


def unparsed_accessions(connection: sqlite3.Connection) -> list[str]:
    return [r[0] for r in connection.execute(
        "SELECT accession FROM sec_filing WHERE status = 'unparsed' ORDER BY accession")]


def _single_capture(connection: sqlite3.Connection, accession: str) -> tuple[str, datetime]:
    """The one retained header capture of ``accession`` and its observation time."""
    filing = connection.execute("SELECT header_capture_version FROM sec_filing WHERE accession = ?",
                                (accession,)).fetchone()
    observed = connection.execute(
        "SELECT capture_version, last_capture_version, first_observed_at_utc, last_observed_at_utc "
        "FROM sec_observation WHERE channel = 'header' AND accession = ?", (accession,)).fetchone()
    if filing is None or not filing[0]:
        raise ReplayError(f"{accession}: no header capture recorded")
    if observed is None:
        raise ReplayError(f"{accession}: no header observation")
    first, last, first_at, last_at = observed
    if not (first == last == filing[0]) or first_at != last_at:
        raise ReplayError(f"{accession}: more than one header capture; one retained capture is required")
    return first, parse_utc(first_at)


def _party_ciks(connection: sqlite3.Connection, accession: str) -> list[int]:
    return [int(r[0]) for r in connection.execute(
        "SELECT DISTINCT cik FROM sec_filing_party WHERE accession = ? ORDER BY cik", (accession,))]


def _load_capture(connection: sqlite3.Connection, store: DataStore, version: str, accession: str) -> tuple[dict, str, str]:
    """The retained SEC header response, checked for provider, endpoint, status and exact URL."""
    try:
        manifest = store.get(version)
        path = store.verified_path(manifest, "raw")
    except (OSError, ValueError) as error:
        raise ReplayError(f"{accession}: capture {version} unavailable or changed ({error})") from error
    contract = manifest.get("contract") or {}
    if (manifest.get("provider") != CAPTURE_PROVIDER or contract.get("provider") != CAPTURE_PROVIDER
            or contract.get("endpoint") != CAPTURE_ENDPOINT or manifest.get("origin") != "provider_response"):
        raise ReplayError(f"{accession}: capture {version} is not an SEC {CAPTURE_ENDPOINT} provider response")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("http_status") != 200:
        raise ReplayError(f"{accession}: capture {version} is not an HTTP 200 header response")
    expected = {header_url(cik, accession) for cik in _party_ciks(connection, accession)}
    if payload.get("url") not in expected:
        raise ReplayError(f"{accession}: capture {version} URL is not this filing's header URL")
    return payload, manifest["raw_sha256"], payload["url"]


def _replay_entry(connection: sqlite3.Connection, store: DataStore, accession: str) -> dict:
    version, observed_at = _single_capture(connection, accession)
    payload, raw_sha, url = _load_capture(connection, store, version, accession)
    captured_at = datetime.fromisoformat(payload["observed_at"])
    if captured_at != observed_at:
        raise ReplayError(f"{accession}: capture time differs from the header observation")
    parsed = parse_filing_header(payload.get("body") or "", accession)
    status, reasons = parsed["status"], list(parsed["reasons"])
    if status == "complete":
        try:
            sessions.parse_acceptance(parsed["acceptance_raw"])
        except ValueError:
            status, reasons = "unparsed", reasons + ["invalid ACCEPTANCE-DATETIME"]
    return {"accession": accession, "header_capture_version": version, "capture_raw_sha256": raw_sha,
            "captured_at_utc": captured_at.astimezone(timezone.utc).isoformat(), "replay_status": status,
            "reasons": reasons, "form": parsed["form"], "acceptance_raw": parsed["acceptance_raw"],
            "items": parsed["items"], "unknown_items": parsed["unknown_items"],
            "filer_ciks": sorted(p["cik"] for p in parsed["parties"] if p["role"] == "filer"),
            "header_url": url}


def build_replay_record(connection: sqlite3.Connection, store: DataStore, *, code_commit: str,
                        now: datetime | None = None) -> dict:
    """Replay every unparsed live filing once. An empty record is valid."""
    accessions = unparsed_accessions(connection)
    if len(accessions) != len(set(accessions)):
        raise ReplayError("Duplicate unparsed accessions")
    records = [_replay_entry(connection, store, accession) for accession in accessions]
    return {"record": RECORD_KIND, "version": RECORD_VERSION,
            "created_at_utc": (now or datetime.now(timezone.utc)).isoformat(),
            "code_commit": code_commit, "parser": "deepstock.data.sec_edgar.parse_filing_header",
            "accession_count": len(accessions), "accession_set_sha256": accession_set_sha256(accessions),
            "replayed_complete": sum(r["replay_status"] == "complete" for r in records),
            "still_unparsed": sum(r["replay_status"] != "complete" for r in records),
            "records": records}


def write_replay_record(record: dict, folder: Path) -> tuple[Path, str]:
    """Write the record and a separate receipt holding its SHA-256."""
    stamp = datetime.fromisoformat(record["created_at_utc"]).strftime("%Y%m%dT%H%M%SZ")
    path = Path(folder) / f"live-header-replay-{stamp}.json"
    if path.exists():
        raise ReplayError(f"{path.name} exists; replay records are never overwritten")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=1, sort_keys=True), encoding="utf-8")
    sha = digest(path)
    Path(str(path) + ".sha256").write_text(f"{sha}  {path.name}\n", encoding="utf-8")
    return path, sha


def _read_receipt(path: Path) -> str:
    receipt = Path(str(path) + ".sha256")
    if not receipt.is_file():
        raise ReplayError("Replay record receipt (.sha256) is missing")
    parts = receipt.read_text(encoding="utf-8").split()
    if len(parts) != 2 or parts[1] != path.name or len(parts[0]) != 64:
        raise ReplayError("Replay record receipt is malformed")
    return parts[0]


def verify_replay_record(path: Path, expected_sha256: str, connection: sqlite3.Connection, store: DataStore, *,
                         code_commit: str) -> dict:
    """Check hash and receipt, structure and counters, completeness, captures and every replayed field."""
    path = Path(path)
    if not path.is_file():
        raise ReplayError(f"Replay record missing: {path}")
    actual = digest(path)
    if actual != str(expected_sha256 or "").strip().lower():
        raise ReplayError("Replay record SHA-256 does not match the expected hash")
    if _read_receipt(path) != actual:
        raise ReplayError("Replay record receipt does not match the record")
    record = json.loads(path.read_text(encoding="utf-8"))
    if set(record) != set(RECORD_KEYS) or record["record"] != RECORD_KIND or record["version"] != RECORD_VERSION:
        raise ReplayError("Not a live header replay record of the expected structure")
    if record["code_commit"] != code_commit:
        raise ReplayError("Replay record was built by a different code commit; rebuild it with the released code")
    entries = record["records"]
    listed = [r.get("accession") for r in entries]
    if listed != sorted(set(listed)):
        raise ReplayError("Replay record lists an accession more than once or out of order")
    complete = sum(r.get("replay_status") == "complete" for r in entries)
    if (record["accession_count"] != len(entries) or record["replayed_complete"] != complete
            or record["still_unparsed"] != len(entries) - complete):
        raise ReplayError("Replay record counters do not match its records")
    current = unparsed_accessions(connection)
    if listed != current or record["accession_set_sha256"] != accession_set_sha256(current):
        raise ReplayError("Replay record does not cover exactly the live unparsed filings; rebuild it")
    for entry in entries:
        if set(entry) != set(ENTRY_KEYS):
            raise ReplayError(f"{entry['accession']}: replay record entry has unexpected fields")
        fresh = _replay_entry(connection, store, entry["accession"])
        for key in ENTRY_KEYS:
            if fresh[key] != entry[key]:
                raise ReplayError(f"{entry['accession']}: replay record field {key} does not verify")
    return {"file": path.name, "sha256": actual, "code_commit": record["code_commit"],
            "accession_count": record["accession_count"], "accession_set_sha256": record["accession_set_sha256"],
            "replayed_complete": record["replayed_complete"], "still_unparsed": record["still_unparsed"],
            "records": entries}
