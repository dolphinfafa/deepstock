"""Capture SEC Form 3/4/5 quarterly archives on the quantitative host. No price or outcome requests."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
import os
from types import SimpleNamespace
from zipfile import ZipFile

import httpx

from deepstock.data.sec_edgar import TokenBucket, sec_gate
from deepstock.strategies.us.sec_events.fair_access import FairAccessClient

HISTORY = Path("artifacts/research/us_sec_event_history")
ROOT = HISTORY.parent / "h7-development-v1"
URL = "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/"
QUARTERS = ["2014q4"] + [f"{y}q{q}" for y in range(2015, 2025) for q in range(1, 5)]


def check(path):
    with ZipFile(path) as z:
        members = {n.upper() for n in z.namelist()}
        if not {"SUBMISSION.TSV", "REPORTINGOWNER.TSV", "NONDERIV_TRANS.TSV", "FOOTNOTES.TSV"} <= members:
            raise ValueError("Incomplete ownership tables")
        if z.testzip() is not None:
            raise ValueError("Corrupt SEC archive")


class Bulk:
    """Fixed official URL only. Share the existing history cooldown and preserve byte-level receipts."""
    def __init__(self, client):
        self.http = client
        self.limit = TokenBucket(1)

    def get(self, endpoint, url):
        ok, reason = sec_gate()
        if not ok or endpoint not in QUARTERS or url != URL + endpoint + "_form345.zip":
            raise ValueError(reason if not ok else "Unregistered request")
        self.limit.acquire()
        now = datetime.now(timezone.utc)
        target = ROOT / (endpoint + "_form345.zip")
        temp = ROOT / (endpoint + now.strftime("-%Y%m%dT%H%M%S%f.part"))
        digest = sha256()
        with self.http.stream("GET", url, headers={"User-Agent": os.environ["DEEPSTOCK_SEC_USER_AGENT"]}) as r:
            with temp.open("xb") as out:
                for chunk in r.iter_bytes():
                    if out.tell() + len(chunk) > 128 * 2**20:
                        raise ValueError("Unexpected archive size")
                    digest.update(chunk)
                    out.write(chunk)
        stamp = datetime.now(timezone.utc)
        record = dict(url=url, observed=stamp.isoformat(), status=r.status_code, digest=digest.hexdigest(),
                      size=temp.stat().st_size, attempt=temp.name)
        with (ROOT / "requests.jsonl").open("a", encoding="ascii") as fp:
            print(json.dumps(record), file=fp)
        if r.status_code == 200:
            check(temp)
            if target.exists():
                raise FileExistsError(target)
            temp.rename(target)
        return SimpleNamespace(http_status=r.status_code, observed_at=stamp, capture_version=record["digest"])


def verify(q):
    path = ROOT / (q + "_form345.zip")
    digest = sha256(path.read_bytes()).hexdigest()
    records = (ROOT / "requests.jsonl").read_text(encoding="ascii").splitlines()
    if not any(r["url"] == URL + path.name and r["status"] == 200 and r["digest"] == digest
               for r in map(json.loads, records)):
        raise ValueError("No matching SEC receipt")
    return digest


def main():
    import deepstock.web.config  # noqa: F401
    from deepstock.strategies.cn.auction.forward import _command_lock
    with _command_lock(ROOT, "bulk") as acquired, httpx.Client(timeout=90) as http:
        if not acquired:
            raise RuntimeError("H7 collector busy")
        client = FairAccessClient(Bulk(http), HISTORY / "sec-cooldown.json")
        for q in QUARTERS:
            path = ROOT / (q + "_form345.zip")
            if not path.exists():
                r = client.get(q, URL + path.name)
                if r.http_status != 200:
                    raise RuntimeError(f"{q} HTTP {r.http_status}")
            print(q, path.stat().st_size, verify(q)[:12], flush=True)


if __name__ == "__main__":
    main()
