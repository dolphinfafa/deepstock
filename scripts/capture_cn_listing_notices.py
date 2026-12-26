"""Read fixed issuer notices offline or collect only their exact CNINFO originals on the quantitative node."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timezone
import json
from pathlib import Path
import re
import shutil
import time

import httpx

from deepstock.data.store import digest, write_json
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_public_reports import parse_response
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_statement_evidence import URL, require

AREA = "cn-listing-dates-20261227"
PDFS = "6cdc53c656a0af34e3052e562b6acec545f3e99a20cb3e4f7916341e9411becc"
HTML = "1f7d5741b7d9919f307b8f92faa7a543daf296d83dd5c9f5a0f10ce00d7bab96"
LIMITS = {"pdf": (642, 384 * 2**20, PDFS), "html": (11, 8 * 2**20, HTML)}
RESERVE = 12 * 2**30 + 4 * 2**20
PATH = re.compile(r"finalpage/(20(?:0[5-9]|1\d|20)-\d\d-\d\d)/([0-9]+)\.([pP][dD][fF]|html)")


def valid(name, fields, form):
    hit = PATH.fullmatch(name)
    code, day, size = fields
    require(hit and hit[3].lower() == form and date.fromisoformat(hit[1]).strftime("%Y%m%d") == day
            and "20060227" <= day <= "20201231" and re.fullmatch("[0-9]{6}", code)
            and type(size) is int and 0 <= size <= 32768, "Unapproved public notice")
    return hit[2]


def descriptions(root, form):
    register = root / ("additional.json" if form == "pdf" else "html.json")
    index = json.loads(register.read_bytes())
    total, _, proof = LIMITS[form]
    require(pin(index) == proof and len(index) == total and
            len({valid(path, value, form) for path, value in index.items()}) == total,
            "Different historical document set")
    return index


def contents(data, form):
    if form == "pdf":
        parse_response(200, data)
    else:
        # Only retain the public static file. No scripts, images, frames or links are followed.
        marker = data[:8192].lower()
        require(form == "html" and (b"<html" in marker or b"<body" in marker) and b"</html" in data.lower()
                and b"access denied" not in marker and b"captcha" not in marker, "Non-document HTML response")


def receipt(root, name, fields, form, client=None, room=0):
    docid = valid(name, fields, form)
    path = root / form / (docid + "." + form)
    meta = path.with_suffix(".json")
    if not meta.exists():
        require(client is not None and not path.exists() and not (root / "refused.json").exists(),
                "Missing, incomplete or refused notice")
        path.parent.mkdir(parents=True, exist_ok=True)
        limit = min(room, 32 * 2**20 if form == "pdf" else 2**20, shutil.disk_usage(root).free - RESERVE)
        require(limit > 0, "Insufficient storage")
        time.sleep(1.25)
        with client.stream("GET", URL + name, follow_redirects=False, timeout=90) as response:
            details = dict(path=name, status=response.status_code, received_at=datetime.now(timezone.utc).isoformat())
            if response.status_code != 200 or str(response.url) != URL + name:
                write_json(root / "refused.json", details)
                require(False, "Public document request failed")
            data = bytearray()
            for part in response.iter_bytes():
                require(len(data) + len(part) <= limit, "Response exceeds the remaining storage allowance")
                data.extend(part)
        contents(data, form)
        tmp = path.with_suffix(".part")
        with tmp.open("xb") as out:
            out.write(data)
        tmp.replace(path)
        write_json(meta, dict(details, nbytes=len(data), sha256=digest(path), verified=True))
    item = json.loads(meta.read_bytes())
    require(item["path"] == name and item["status"] == 200 and item["verified"] is True
            and item["nbytes"] == path.stat().st_size and item["sha256"] == digest(path)
            and datetime.fromisoformat(item["received_at"]).tzinfo, "Changed public notice receipt")
    contents(path.read_bytes(), form)
    return path, [item["sha256"], item["received_at"], item["nbytes"]]


def verify(base, form="pdf", *, fetch=False, progress=False):
    root = base / AREA
    index = descriptions(root, form)
    n, budget, proof = LIMITS[form]
    target = root / "manifests" / (form + ".json")
    copies, failed, used = {}, [], 0
    with httpx.Client(follow_redirects=False) as http:
        client = http if fetch and not target.exists() else None
        for i, (name, fields) in enumerate(sorted(index.items(), reverse=True), start=1):
            try:
                _, ref = receipt(root, name, fields, form, client, budget - used)
            except httpx.TransportError:
                failed.append(name)
                require(len(failed) <= 4, "Multiple network failures during notice collection")
                continue
            copies[name] = ref
            used += ref[2]
            require(used <= budget, "Public notice archive exceeds limit")
            if progress and (i in (1, n) or i % 30 == 0):
                print(json.dumps(dict(processed=i, total=n, verified=len(copies), bytes=used)), flush=True)
    result = dict(verified=len(copies), scope=proof, receipts=pin(copies), form=form, size=used,
                  years=dict(Counter(k[10:14] for k in copies)), failed=len(failed),
                  strategy_input_approved=False, returns_examined=False, holdout_locked=True)
    if failed:
        return dict(result, incomplete=True)
    packet = dict(result, records=copies)
    if fetch and not target.exists():
        write_json(target, packet)
    require(len(copies) == n and json.loads(target.read_bytes()) == packet, "Different public notice inventory")
    return dict(result, incomplete=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--form", choices=tuple(LIMITS), default="pdf")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    out = verify(args.base, args.form, fetch=args.fetch, progress=args.progress)
    print(json.dumps(out, sort_keys=True))
    raise SystemExit(int(out["incomplete"]))
