"""One-shot, private daily status evidence. No prices, trading or changes to the base archive."""
from __future__ import annotations

import argparse
import contextlib
from collections import Counter
import csv
from datetime import date, datetime, timezone
import gzip
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import time

from deepstock.data.cn_panel import Archive, MAINLAND
from deepstock.data.store import digest, write_json
from deepstock.research.portfolio.adapters.cn import CODE_CHANGES
from deepstock.research.provenance import text_sha256
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_panel_inputs import DEFAULT, reference
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_filing_checks import ISSUER_SHA
from scripts.report_cn_panel_admission import verified_manifests
from scripts.report_cn_statement_evidence import require
from scripts.report_cn_status_evidence import STATUS, STATUS_SHA

HOME = DEFAULT.with_name("cn-session-evidence-20261226")
CLIENT = "0bf71c6069ab5890ff3596632f9c3f8f1fbc6bfcac582c2f9d6a5c11ab2cfaf8"
FIELDS = ["date", "code", "tradestatus", "isST"]
# Each interval has fewer than 1,500 weekdays. Reject possible paging at 2,000 rows.
SPANS = (("2010-01-01", "2015-06-30"), ("2015-07-01", "2020-12-31"))
PROBE = ("600090.SH", "002411.SZ", "002568.SZ", "600074.SH")
WHOLE = ("2010-01-01", "2020-12-31")


def population(root):
    days, names, refs = reference(Archive(root), "development")
    _, pins = verified_manifests(root, "development", ["issuers"], days, names, refs)
    require(pins["issuers"]["versions_sha256"] == ISSUER_SHA and text_sha256(STATUS) == STATUS_SHA,
            "Changed listing or treatment evidence")
    with STATUS.open(encoding="ascii", newline="") as f:
        first = {r["symbol"] for r in csv.DictReader(f)} | set(PROBE)
    codes = {m["ts_code"] for m in names} | CODE_CHANGES.keys()
    require(len(codes) == 3088 and first < codes, "Different historical codes")
    return sorted(first) + sorted(codes - first), len(first)


def query(symbol, span):
    require(MAINLAND.fullmatch(symbol) and span in (*SPANS, WHOLE), "Out of scope request")
    return dict(code=symbol[7:].lower() + "." + symbol[:6], fields=",".join(FIELDS),
                start_date=span[0], end_date=span[1], frequency="d", adjustflag="3")


def check(record, request):
    require(record["request"] == request and record["status"] == "0" and record["sdk_sha256"] == CLIENT
            and record["columns"] == FIELDS and isinstance(record["rows"], list)
            and datetime.fromisoformat(record["received_at"]).utcoffset() is not None, "Wrong SDK response")
    if (request['start_date'], request['end_date']) != WHOLE:
        require(len(record['rows']) < 2000, 'Possible pagination')
    history = {}
    for row in record["rows"]:
        require(isinstance(row, list) and len(row) == 4, "Changed row shape")
        day, code, traded, st = row
        require(code == request["code"] and request["start_date"] <= day <= request["end_date"]
                and date.fromisoformat(day).isoformat() == day, "Identity or session mismatch")
        key = day.replace("-", "")
        require(key not in history and traded in ("1", "0", "", None) and st in ("1", "0", "", None),
                "Duplicate session or unknown status")
        history[key] = (traded, st)
    return history


def read_record(root, request, expected=None, *, fetch=None):
    path = root / "native" / (pin(request) + ".json.gz")
    if not path.is_file():
        require(fetch is not None and expected is None, "Missing response")
        require(shutil.disk_usage(root).free >= 12 * 1024**3, "Insufficient free space")
        doc = fetch(request)
        require(doc["status"] == "0", "Provider returned an error")
        path.parent.mkdir(exist_ok=True, parents=True)
        body = (json.dumps(doc, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n").encode()
        temp = path.with_suffix(f".{os.getpid()}.tmp")
        with temp.open("xb") as f:
            f.write(gzip.compress(body, mtime=0))
        temp.replace(path)
    raw = path.read_bytes()
    hashed = sha256(raw).hexdigest()
    require(expected is None or expected == hashed, "Changed response")
    return check(json.loads(gzip.decompress(raw)), request), hashed


def read_history(root, code, pins):
    rows = {}
    for span in SPANS:
        req = query(code, span)
        subset, _ = read_record(root, req, pins[pin(req)])
        require(not rows.keys() & subset.keys(), "Overlapping history")
        rows.update(subset)
    return rows


def manifest(root, codes, scope):
    saved = json.loads((root / "manifests" / (scope + ".json")).read_bytes())
    hashes = saved["responses"]
    keys = {pin(query(s, d)) for s in codes for d in SPANS}
    keys.update(pin(query(s, WHOLE)) for s in PROBE if s in codes)
    require(saved["scope"] == scope and saved["base"] == ISSUER_SHA and saved["order"] == pin(codes)
            and saved["complete"] is True and saved["strategy_input_approved"] is False
            and saved["sdk_sha256"] == CLIENT and saved["sha256"] == pin(hashes) and hashes.keys() == keys
            and re.fullmatch("[a-f0-9]{40}", saved["commit"])
            and all(re.fullmatch("[a-f0-9]{64}", d) for d in hashes.values()), "Changed status manifest")
    return saved


def collect(root, codes, priority, revision, fetch):
    hashes = {}
    counts = Counter()
    for i, code in enumerate(codes, 1):
        parts = {}
        for span in SPANS:
            req = query(code, span)
            subset, hashes[pin(req)] = read_record(root, req, fetch=fetch)
            require(not parts.keys() & subset.keys(), "Overlapping intervals")
            parts.update(subset)
            counts["empty_responses"] += int(not subset)
        counts["rows"] += len(parts)
        counts["empty_codes"] += int(not parts)
        if code in PROBE:
            req = query(code, WHOLE)
            full, hashes[pin(req)] = read_record(root, req)
            require(parts == full, "Different statuses between initial and split requests")
        if i in (1, priority, len(codes)) or i % 50 == 0:
            stats = {"codes": i, "total": len(codes), "counts": dict(counts),
                     "at": datetime.now(timezone.utc).isoformat()}
            write_json(root / "progress.json", stats)
            print(json.dumps(stats), flush=True)
        if i in (priority, len(codes)):
            scope = "priority" if i == priority else "development"
            packet = dict(scope=scope, base=ISSUER_SHA, order=pin(codes[:i]), complete=True, counts=dict(counts),
                          responses=hashes, sha256=pin(hashes), sdk_sha256=CLIENT, strategy_input_approved=False)
            path = root / "manifests" / (scope + ".json")
            if not path.exists():
                write_json(path, dict(packet, commit=revision))
            previous = manifest(root, codes[:i], scope)
            previous.pop("commit")
            require(previous == packet, "Changed original manifest")


def client(wheel):
    require(wheel.name == "baostock-0.9.4-py3-none-any.whl" and digest(wheel) == CLIENT,
            "Unverified isolated research SDK")
    sys.path.insert(0, str(wheel.resolve()))
    import baostock as bs
    require(str(wheel.resolve()) in bs.__file__, "Unpinned client")
    return bs


class CheckedSocket:
    """Guard the SDK's delimiter loop against an empty read from a closed peer."""
    def __init__(self, stream):
        self.stream = stream
        self.lost = False

    def send(self, message):
        try:
            self.stream.sendall(message)
        except OSError:
            self.lost = True
            raise
        return len(message)

    def recv(self, size):
        try:
            block = self.stream.recv(size)
            if not block:
                raise ConnectionError("Incomplete public data response")
            return block
        except OSError:
            self.lost = True
            raise

    def close(self):
        self.stream.close()


def connected(bs, context):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        require(bs.login().error_code == "0", "Public session unavailable")
    stream = CheckedSocket(context.default_socket)
    context.default_socket = stream
    return stream


def resilient(bs, context):
    """Reconnect only after a confirmed transport loss. Never retry an API rejection."""
    def attempt(req):
        for delay in (0, 60, 180):
            if delay:
                time.sleep(delay)
                connected(bs, context)
            stream = context.default_socket
            try:
                data = request_one(req)
                require(not stream.lost, "Partial response on broken connection")
                return data
            except Exception:
                if not stream.lost:
                    raise
                stream.close()
        raise ConnectionError("Repeated incomplete public data responses")
    request_one = fetcher(bs)
    return attempt


def fetcher(bs):
    def fetch(req):
        # The SDK may write server errors to stdout. Keep its output private.
        time.sleep(1.05)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            result = bs.query_history_k_data_plus(**req)
            rows = []
            while result.error_code == "0" and result.next():
                rows.append(result.get_row_data())
                require(len(rows) < 2000, "Unexpected paging")
            require(result.error_code == "0", "Status capture interrupted")
            return dict(request=req, status=result.error_code, columns=result.fields, rows=rows, sdk_sha256=CLIENT,
                        received_at=datetime.now(timezone.utc).isoformat())
    return fetch


def main(source, target):
    require(source.resolve() != target.resolve() and source.resolve() not in target.resolve().parents
            and target.resolve() not in source.resolve().parents, "Use independent evidence storage")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=Path(__file__).parent, text=True).strip()
    require(not subprocess.check_output(["git", "status", "--porcelain", "-uno"], cwd=Path(__file__).parent),
            "Use a clean checkout")
    os.umask(0o077)
    codes, priority = population(source)
    with _command_lock(target, "daily-status") as acquired:
        require(acquired, "An independent status capture is already running")
        if (target / "manifests/development.json").exists():
            collect(target, codes, priority, revision, None)
            return
        socket.setdefaulttimeout(35)
        bs = client(target / "tools" / "baostock-0.9.4-py3-none-any.whl")
        from baostock.common import context
        connected(bs, context)
        try:
            collect(target, codes, priority, revision, resilient(bs, context))
        finally:
            if not context.default_socket.lost:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    bs.logout()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT)
    parser.add_argument("--target", type=Path, default=HOME)
    args = parser.parse_args()
    main(args.source, args.target)
