"""Read or capture the fixed mainland public report sets, without credentials or alternate sources."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import os
import re
import shutil
import time

import httpx

from deepstock.data.store import digest, write_json
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_interim_comparisons import SECURITY
from scripts.report_cn_statement_evidence import URL, require, verify_pdf


def resolve(partial, roots):
    """Reuse only a receipt with the right full path. Reject a changed earlier copy."""
    require(SECURITY.fullmatch(partial), "Only development CNINFO paths")
    for base in roots:
        file = base / "pdf" / partial.split("/")[-1].lower()
        if file.is_file():
            meta = json.loads(file.with_suffix(".json").read_bytes())
            if meta["path"] != partial:
                continue
            verify_pdf(dict(source=URL + partial, document_sha256=meta["sha256"]), base)
            return file, meta["sha256"]
    return None


def parse_response(status, raw):
    require(status == 200 and raw.startswith(b"%PDF-") and b"%%EOF" in raw[-2048:],
            "Non-document or incomplete download")


def retrieve(client, partial, root):
    """A single direct request. Stop on any service or format failure."""
    require(SECURITY.fullmatch(partial), "Unreviewed or out-of-scope public URL")
    day = datetime.fromisoformat(partial[10:20])
    require(2010 <= day.year <= 2020, "Outside development")
    target = root / "pdf" / partial.split("/")[-1].lower()
    target.parent.mkdir(exist_ok=True, parents=True)
    require(not target.exists() and not target.with_suffix(".json").exists(), "Would overwrite existing evidence")
    require(shutil.disk_usage(root).free >= 12 * 2**30, "Insufficient space for more public reports")
    time.sleep(1.25)
    response = client.get(URL + partial, follow_redirects=False, timeout=90.0)
    require(str(response.url) == URL + partial, "Unexpected document host")
    body = response.content
    parse_response(response.status_code, body)
    require(shutil.disk_usage(root).free - len(body) >= 12 * 2**30, "Report exceeds remaining storage")
    meta = dict(status=200, path=partial, received_at=datetime.now(timezone.utc).isoformat(),
                nbytes=len(body), sha256=sha256(body).hexdigest(), verified=True)
    temp = target.with_suffix(f".{os.getpid()}.part")
    with temp.open("xb") as out:
        out.write(body)
    temp.replace(target)
    write_json(target.with_suffix(".json"), meta)
    require(digest(target) == meta["sha256"], "Public document integrity failure")
    return resolve(partial, [root])


def collect(paths, root, reuse, label, *, fetch=False):
    """Fixed-order inventory, resumable only through verified earlier receipts."""
    require(re.fullmatch("[a-z0-9_-]+", label) and len(paths) == len(set(paths)) > 0,
            "Wrong inventory label or repeated path")
    folder = root / "manifests"
    stamp = folder / (label + ".json")
    records, missing = {}, []
    transferred = 0
    if fetch:
        require(all(k.resolve() != root.resolve() for k in reuse), "Separate public evidence store required")
        folder.mkdir(exist_ok=True, parents=True)
    with httpx.Client(follow_redirects=False) as client:
        for i, path in enumerate(paths, 1):
            entry = resolve(path, [*reuse, root])
            if entry is None:
                require(fetch and not stamp.exists(), "Missing offline public evidence")
                try:
                    entry = retrieve(client, path, root)
                except httpx.TransportError:
                    missing.append(path)
                    require(len(missing) <= 5, "Public document connection failed repeatedly")
                    continue
                transferred += 1
            _, records[path] = entry
            if fetch and (i % 50 == 0 or i == len(paths)):
                record = dict(done=i, requested=len(paths), downloaded=transferred,
                              received_at=datetime.now(timezone.utc).isoformat(), transport_errors=len(missing))
                write_json(folder / (label + "-progress.json"), record)
                print(json.dumps(record), flush=True)
    require(not missing and len(records) == len(paths), "Missing public documents")
    result = dict(records=records, sha256=pin(records), order=pin(paths), strategy_input_approved=False)
    if fetch and not stamp.exists():
        write_json(stamp, result)
    require(json.loads(stamp.read_bytes()) == result, "Changed public inventory")
    return result["sha256"]
