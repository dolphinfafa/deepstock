"""Verify public history labels and private dated receipts. No CLI requests or data edits."""
from __future__ import annotations

import argparse
from datetime import date, datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import time

import httpx

from scripts.cn_control_secondary_ledger import DEFAULT, RESERVE, SAFETY, _command_lock, now, persist, pin, require, write
from scripts.report_cn_daily_conflicts import headings


ROOT = "cn-monthly-third-20261228"
GROUPS = (
    ("20140529", "20140529", ("600109", "600110")),
    ("20141027", "20141027", ("600023", "600026")),
    ("20141225", "20141225", ("002241", "002242")),
    ("20190520", "20190520", ("601828", "601838")),
    ("20140101", "20140630", ("002564",)),
)
LIMIT = 1024**2
STAGES = {1: 1, 2: 4, 3: 5}


def jobs(stage):
    require(type(stage) is int and stage in STAGES, "Unknown public request stage")
    tasks = []
    for start, end, symbols in GROUPS[:STAGES[stage]]:
        for code in symbols:
            page = f"https://q.stock.sohu.com/cn/{code}/lshq.shtml"
            url = f"https://q.stock.sohu.com/hisHq?code=cn_{code}&start={start}&end={end}&stat=0&order=A&period=d&rt=json"
            tasks.extend([[code, start, end, "label", page], [code, start, end, "daily", url]])
    return tasks


def path_for(root, job):
    require(job in jobs(3), "Unregistered public history")
    return root / "source" / (job[0]+"-"+job[3])


def read(root, job, *, resolve=path_for):
    folder = resolve(root, job)
    before, saved = (json.loads((folder / (n+".json")).read_bytes()) for n in ("attempt", "receipt"))
    require(job == before["job"] and saved["url"] == job[-1] and saved["status"] == 200
            and saved["mime"] == ("text/html" if job[3] == "label" else "application/x-javascript")
            and re.fullmatch(r"[0-9a-f]{64}", saved["body"]), "Different history or rejected request")
    t, u = (datetime.fromisoformat(x) for x in (before["started"], saved["received"]))
    require(t.utcoffset() is not None and u.utcoffset() is not None and t <= u, "Invalid observation")
    raw = (folder / (saved["body"]+".bin")).read_bytes()
    require(0 < len(raw) == saved["size"] <= LIMIT and sha256(raw).hexdigest() == saved["body"],
            "Changed public response")
    return raw, pin([before, saved])


def single(root, job, client, *, resolve=path_for):
    folder = resolve(root, job)
    require(not folder.exists() and shutil.disk_usage(root).free >= RESERVE + 18*LIMIT,
            "Earlier attempt or insufficient space")
    folder.mkdir(parents=True, exist_ok=False)
    write(folder / "attempt.json", dict(job=job, started=now()))
    with client.stream("GET", job[-1], headers={"Accept-Encoding": "identity"}) as response:
        mime = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
        status = dict(status=response.status_code, mime=mime, url=str(response.url), received=now())
        if status["status"] != 200 or status["url"] != job[-1]:
            write(folder / "stop.json", status)
        require(status["status"] == 200 and status["url"] == job[-1] and not response.history
                and response.headers.get("Content-Encoding", "identity") == "identity", "Unexpected public response")
        data = bytearray()
        for fragment in response.iter_raw(chunk_size=65536):
            require(len(data)+len(fragment) <= LIMIT, "Oversized body")
            data.extend(fragment)
        require(0 < len(data) == int(response.headers.get("Content-Length", len(data))), "Empty or truncated body")
        digest = sha256(data).hexdigest()
        with (folder / (digest+".bin")).open("xb") as dst:
            dst.write(data)
        status.update(body=digest, size=len(data), received=now())
        write(folder / "receipt.json", status)
    return read(root, job, resolve=resolve)


def archive(base, stage, *, authorization):
    root = base / ROOT
    tasks = jobs(stage)
    require(pin(tasks) == QUEUES[stage] and authorization == (stage, pin(tasks), LIMIT), "Wrong public archive authorization")
    previous = len(jobs(stage-1)) if stage > 1 else 0
    with _command_lock(root, "capture") as owned:
        require(owned, "Public evidence job is busy")
        if previous:
            require(pin(inspect(base, stage-1)) == PROOFS[stage-1], "Earlier verification changed")
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=25) as client:
            for i, job in enumerate(tasks):
                if i >= previous:
                    if i:
                        time.sleep(1.25)
                    raw, _ = single(root, job, client)
                else:
                    raw, _ = read(root, job)
                parse(raw, job)
    return inspect(base, stage)


def labels(raw, code):
    from lxml import html

    decoded = raw.decode("gb18030")
    headings(decoded, code)
    doc = html.fromstring(decoded)
    rows = [["".join(c.text_content().split()) for c in r.xpath("./th|./td")] for r in doc.xpath("//tr")]
    require(any(r[:10] == ["\u65e5\u671f", "\u5f00\u76d8", "\u6536\u76d8", "\u6da8\u8dcc\u989d", "\u6da8\u8dcc\u5e45", "\u6700\u4f4e", "\u6700\u9ad8",
                           "\u6210\u4ea4\u91cf(\u624b)", "\u6210\u4ea4\u91d1\u989d(\u4e07)", "\u6362\u624b\u7387"] for r in rows),
            "Missing or different rate and quantity columns")
    return {}


QUEUES = {
    1: "b987a5ff9179e546899d7bc7b8d3d7c1d82db1627996512b82fe25ea5e9dc72c",
    2: "68073fe643632ce8b1fa368e6efde31061b3aa2d35f2e54fb85c03b1a7f4944e",
    3: "733ebcb356c968d23d36ffee00fb843dea500cc5c2ea84871f227b39117b5e7f",
}
PROOFS = {
    1: "03b2b5d84f2ab9ba269a426871f06260d1d9268e60a02d8271c2f864ea2f6e59",
    2: "5430a9acd86c61626aec76f153166e7ef2120a57609ccaad69a08a0dea699559",
    3: "0750efcf825cb41a07e44450f2e27400dbd8da2f7d86c3355fbf955e28a2398b",
}


def mark(code, day, column, integer):
    require(column in ("close", "lots", "turnover") and type(integer) is int and integer >= 0,
            "Bad integer display")
    return pin([ROOT, code, day, column, integer])


def parse(raw, job):
    code, start, end, kind, _ = job
    require(kind in ("label", "daily") and re.fullmatch(r"[0-9]{6}", code) and start <= end, "Invalid history")
    if kind == "label":
        return labels(raw, code)
    data = json.loads(raw.decode("gb18030"))
    require(type(data) is list and len(data) == 1 and type(data[0]) is dict and data[0].get("code") == "cn_"+code
            and type(data[0].get("status")) is int and data[0]["status"] == 0 and type(data[0].get("hq")) is list,
            "Changed historical symbol or response")
    records = {}
    for row in data[0]["hq"]:
        require(isinstance(row, list) and len(row) == 10 and all(isinstance(row[i], str) for i in (0, 2, 7, 9))
                and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", row[0]), "Invalid date field")
        day = date.fromisoformat(row[0]).strftime("%Y%m%d")
        require(start <= day <= end and day not in records and re.fullmatch(r"[0-9]+\.[0-9]{2}", row[2])
                and re.fullmatch(r"[0-9]+", row[7]), "Invalid day, unit or close")
        close, volume = int(row[2].replace(".", "")), int(row[7])
        require(close > 0 and volume > 0, "Nonpositive quote or zero volume")
        rate = row[9]
        if rate in ("-", "--", ""):
            value = None
        else:
            require(re.fullmatch(r"[0-9]+\.[0-9]{2}%", rate), "Rate unit or precision changed")
            value = int(rate[:-1].replace(".", ""))
        records[day] = dict(close=mark(code, day, "close", close), lots=mark(code, day, "lots", volume),
                            rate=mark(code, day, "turnover", value) if value is not None else None,
                            printed_zero=value == 0)
    require(list(records) == sorted(records) and (len(records) == 1 if start == end else 0 < len(records) < 183),
            "Absent, excessive or reordered observation")
    return records


def inspect(base, stage):
    queue = jobs(stage)
    refs, rows = {}, {}
    for job in queue:
        raw, marker = read(base / ROOT, job)
        code, _, _, label, _ = job
        refs[code+"/"+label] = marker
        result = parse(raw, job)
        if label == "daily":
            rows[code] = result
    require(len(refs) == 2*len(rows) == len(queue) and pin(queue) == QUEUES[stage], "Incorrect response scope")
    return dict(host="quantitative", stage=stage, queue=pin(queue), sources=refs, records=rows, **SAFETY)


def counts(data):
    rows = [r for d in data["records"].values() for r in d.values()]
    return dict(requests=len(data["sources"]), histories=len(data["records"]), positive=len(rows),
                rates=sum(r["rate"] is not None for r in rows), zero=sum(r["printed_zero"] for r in rows))


def report(base=DEFAULT.parent, *, stage, save=False):
    data = inspect(base, stage)
    require(pin(data) == PROOFS[stage], "Different public history receipts")
    if save:
        persist(base / ROOT / "checks", data)
    return dict(proof=PROOFS[stage], counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--stage", choices=(1, 2, 3), type=int, required=True)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
