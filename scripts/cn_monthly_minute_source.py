"""Verify the pinned public 1-minute archive and select development dates only."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import shutil
import time
from urllib.parse import urljoin, urlsplit

import httpx

from deepstock.data.store import ROOT, write_json
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.report_cn_activity_plan import CONTROL, pin, require


BASE = ROOT / "artifacts/research"
STORE = BASE / "cn-monthly-minute-public-20261228"
SOURCE = "neigezhu/china-a-share-1min-ohlcv"
REVISION = "ba589a11534825044fe5a6b84838f50ba8d8d188"
DATES = "9ce3335ed4af47d4c6ac574a099df1794023ad46900ea10aa552f68855f01e57"
INDEX = "af7f4094301de386f887f25605e00dd4baf07d4eca04de636dbcd409fd6c3391"
METADATA = {"metadata": "c6c3f25bfefc0bedf9a29d9641407513e562f5d5cd1dbfc63ad68c6ad4fd2400",
            "inventory": "0ef934918321e4a88e85e88b3692c8725e998f0c24b8cf2e6ce855d60f8f694c"}
PAGES = ("LICENSE", "README.md", "metadata/source_provenance.json", "metadata/summary.json",
         "metadata/coverage_by_instrument.csv", "metadata/absent_instruments.csv", "metadata/market_calendar.csv",
         "metadata/missing_intervals.csv", "metadata/no_bar_day_classification.csv")
DOMAIN = "https://huggingface.co"
FIRST = "000409.SZ"
RESERVE = 12*2**30
SAFETY = dict(holdout_locked=True, strategy_input_approved=False, outcomes_examined=False,
              prices_read=False, historical_delivery_verified=False, orders_authorized=False)


def utc():
    return datetime.now(timezone.utc).isoformat()


def catalog(root):
    results, refs = {}, {}
    for name, digest in METADATA.items():
        directory = root / name
        start, end = [json.loads((directory / (k+".json")).read_bytes()) for k in ("attempt", "status")]
        address = DOMAIN+"/api/datasets/"+SOURCE+("/revision/"+REVISION+"?blobs=true" if name == "inventory" else "")
        body = (directory / "public.json").read_bytes()
        require(sha256(body).hexdigest() == end["digest"] == digest and start["url"] == address and end["status"] == 200
                and 0 < len(body) == end["size"] and datetime.fromisoformat(start["observed"]) <=
                datetime.fromisoformat(end["observed"]), "Changed public catalog")
        doc = json.loads(body)
        require(doc["id"] == SOURCE and doc["sha"] == REVISION and doc["private"] is doc["gated"] is False
                and doc["cardData"]["license"] == "apache-2.0", "Changed access, revision or license")
        results[name] = {x["rfilename"]: x for x in doc["siblings"]}
        require(len(results[name]) == len(doc["siblings"]) == 5812, "Wrong dataset inventory")
        refs[name] = pin([start, end])
    require(results["metadata"].keys() == results["inventory"].keys(), "Different source files")
    return results["inventory"], refs


def record_path(symbol):
    require(re.fullmatch(r"[0-9]{6}\.(SZ|SH)", symbol), "Unexpected symbol")
    return "data/stock_1m/"+symbol[-2:]+"/"+symbol[:6]+".parquet"


def selection(root):
    index, refs = catalog(root)
    dates = json.loads((root / "development-dates.json").read_bytes())
    require(pin(dates) == DATES and len(dates) == 204 and sum(map(len, dates.values())) == 1852,
            "Different activity calendar")
    files = {s: index.get(record_path(s)) for s in dates}
    require(pin(files) == INDEX and [code for code, row in files.items() if row is None] == ["000043.SZ"]
            and sum(r["size"] for r in files.values() if r) == 2020882842, "Unexpected archive coverage")
    return dates, files, {k: index[k] for k in PAGES}, refs


def target(row):
    name = row["rfilename"]
    require(name in PAGES or re.fullmatch(r"data/stock_1m/(SZ|SH)/[0-9]{6}\.parquet", name), "Unselected file")
    require(0 < row["size"] < 15*2**20 and re.fullmatch("[a-f0-9]{40}", row["blobId"]), "Wrong metadata")
    return DOMAIN+"/datasets/"+SOURCE+"/resolve/"+REVISION+"/"+name


def redirect(url):
    endpoint = urlsplit(url)
    require(endpoint.scheme == "https" and endpoint.netloc in ("huggingface.co", "us.aws.cdn.hf.co") and not endpoint.fragment,
            "Unexpected repository redirect")
    if endpoint.netloc == "huggingface.co":
        require(endpoint.path.startswith("/api/resolve-cache/datasets/"+SOURCE+"/"+REVISION+"/"),
                "Different repository destination")
    else:
        require(endpoint.path.startswith("/xet-bridge-us/"), "Wrong repository storage")
    return endpoint.netloc


def integrity(body, row):
    require(len(body) == row["size"], "Wrong byte count")
    digest = sha256(body).hexdigest()
    if "lfs" in row:
        require(row["lfs"]["size"] == len(body) and digest == row["lfs"]["sha256"], "Different LFS object")
    else:
        require(sha1(f"blob {len(body)}\0".encode()+body).hexdigest() == row["blobId"], "Different Git object")
    return digest


def folder(root, row):
    return root / ("minutes" if row["rfilename"].endswith(".parquet") else "files") / pin(row)


def retrieve(root, row, budget, client):
    url = target(row)
    dest = folder(root, row)
    require(not dest.exists() and row["size"] <= budget and shutil.disk_usage(root).free >= RESERVE+budget,
            "Attempt already made or insufficient free space")
    dest.mkdir(parents=True, exist_ok=False)
    write_json(dest / "attempt.json", dict(source=url, started=utc(), record=pin(row)))
    route, body = [], bytearray()
    for _ in range(4):
        with client.stream("GET", url, headers={"Accept-Encoding": "identity"}) as response:
            status = response.status_code
            route.append([urlsplit(url).netloc, status])
            write_json(dest / "route.json", dict(steps=route, observed=utc()))
            if status in (301, 302, 303, 307, 308):
                url = urljoin(url, response.headers["location"])
                host = redirect(url)
                if host == "us.aws.cdn.hf.co":
                    require(row.get("lfs") and response.headers.get("x-linked-etag", "").strip('"') ==
                            row["lfs"]["sha256"], "Repository version mismatch")
                continue
            require(status == 200 and not response.history and response.headers.get(
                    "content-encoding", "identity") == "identity", "Public file unavailable or altered")
            for chunk in response.iter_raw(chunk_size=2**16):
                require(len(body)+len(chunk) <= row["size"], "Oversized response")
                body.extend(chunk)
            break
    digest = integrity(bytes(body), row)
    with (dest / "source.bin").open("xb") as stream:
        stream.write(body)
    write_json(dest / "receipt.json", dict(sha256=digest, size=len(body), received=utc(), route=route))
    return verify(root, row)


def verify(root, row):
    dest = folder(root, row)
    attempt, route, receipt = [json.loads((dest / (k+".json")).read_bytes()) for k in ("attempt", "route", "receipt")]
    times = [datetime.fromisoformat(t) for t in (attempt["started"], route["observed"], receipt["received"])]
    require(attempt["source"] == target(row) and attempt["record"] == pin(row)
            and all(t.utcoffset() is not None for t in times) and times == sorted(times)
            and 1 <= len(route["steps"]) <= 4 and receipt["route"] == route["steps"]
            and route["steps"][0][0] == "huggingface.co" and route["steps"][-1][1] == 200
            and all(x[1] in (301, 302, 303, 307, 308) for x in route["steps"][:-1]),
            "File location or time mismatch")
    body = (dest / "source.bin").read_bytes()
    require(receipt["size"] == row["size"] and integrity(body, row) == receipt["sha256"], "Changed file receipt")
    return body, pin([attempt, route, receipt])


PILOT = (FIRST, "600228.SH", "000413.SZ", "000629.SZ", "600515.SH")
STEPS = {1: 1, 2: 2, 3: 5, 4: 203}
INITIAL = "0800e6dfa5e562bc183cfc22bced62a8e21d5270451d93a20fd07687639ed3e7"
PROOFS = {
    1: "a3b8ca6a23875f4a1fa162f498324463861c3b607cca5d35d258e39becd11b98",
    2: "9f154319c44d39c0ce94dccdf7ade647841a9ab465953eaf07bfb748a2491c74",
    3: "23a021912fbe665544a175e72719a23e1395c4b7433e8577db86f10a5fd6c628",
    4: "97608de3d1b058ffb3541a4c29c5ba26fa6567ae847b7b1179eb7765849e7f9a",
}
CLOCK = tuple(range(9*60+30, 11*60+31))+tuple(range(13*60+1, 15*60+1))
TERMS = ("symbol", "exchange", "timestamp", "volume")
PHYSICAL = ["symbol", "exchange", "timestamp", "open", "high", "low", "close", "volume", "turnover"]


def listed(files, stage):
    require(type(stage) is int and stage in STEPS, "Unknown file stage")
    targets = {k for k, r in files.items() if r is not None}
    require(set(PILOT) <= targets and len(targets) == STEPS[4] and all(
            files[k]["rfilename"] == record_path(k) and files[k]["size"] <= 13941877 and
            files[k]["lfs"]["size"] == files[k]["size"] for k in targets), "Wrong source path, count or size")
    return [*PILOT, *sorted(targets-set(PILOT))][:STEPS[stage]]


def dates_filter(days):
    from datetime import date, timedelta

    require(days and sorted(set(days)) == days, "Missing or repeated session")
    predicates = []
    for d in days:
        require(re.fullmatch(r"[0-9]{8}", d) and "20100101" <= d <= "20201231", "Not a development session")
        start = datetime.fromisoformat(date.fromisoformat(d).isoformat())
        predicates.append([("timestamp", ">=", start), ("timestamp", "<", start+timedelta(days=1))])
    return predicates


def minute(ts):
    require(ts.tzinfo is None and ts.second == ts.microsecond == 0, "Unexpected timestamp precision")
    pos = ts.hour*60+ts.minute
    require(570 <= pos <= 690 or 780 <= pos <= 900, "Outside the published sessions")
    return pos


def summary(symbol, day, values):
    if not values:
        return dict(day=day, rows=0, grid="missing")
    labels = [k for k, _ in values]
    require(all(type(x) is int and x >= 0 for _, x in values), "Wrong volume unit")
    positive = sorted(set(t for t, v in values if v > 0))
    unexpected = sorted(set(labels)-set(CLOCK))
    unique = len(set(labels))
    tag = ("duplicate" if unique != len(labels) else "unordered" if labels != sorted(labels) else
           "other" if unexpected else "complete" if tuple(labels) == CLOCK else "partial")
    return dict(day=day, rows=len(labels), grid=tag, unique=unique, outside=unexpected,
                missing=len(set(CLOCK)-set(labels)), activity=len(positive), total=pin([symbol, day, sum(v for _, v in values)]),
                first=positive[0] if positive else None, last=positive[-1] if positive else None,
                positive=hex(sum(1 << (t-570) for t in positive)), original=pin(values))


def extract(raw, symbol, days, *, compute=summary):
    import pyarrow as pa
    import pyarrow.parquet as pq

    predicates = dates_filter(days)
    require(pa.__version__ == "27.0.0" and pa.Codec.is_available("zstd"), "Use the pinned Parquet reader")
    schema = pq.ParquetFile(pa.BufferReader(raw)).schema_arrow
    require(schema.names == PHYSICAL and schema.metadata == {b"dataset_schema_version": b"1"}
            and [str(schema.field(k).type) for k in TERMS] == ["string", "string", "timestamp[us]", "int64"],
            "Unexpected minute data contract")
    table = pq.read_table(pa.BufferReader(raw), columns=list(TERMS), filters=predicates, use_threads=False,
                          pre_buffer=False)
    require(table.column_names == list(TERMS) and table.num_rows <= 500*len(days), "Unexpected daily count or fields")
    groups = {day: [] for day in days}
    for r in table.to_pylist():
        stamp = r["timestamp"]
        d = stamp.strftime("%Y%m%d")
        require(d in groups and symbol == r["symbol"]+"."+r["exchange"], "Different security or day")
        groups[d].append((minute(stamp), r["volume"]))
    return [compute(symbol, day, seq) for day, seq in groups.items()]


def metadata(root, pages, dates, files):
    import csv
    import io

    receipts, bodies = {}, {}
    for key, page in pages.items():
        bodies[key], receipts[key] = verify(root, page)
    info = json.loads(bodies["metadata/source_provenance.json"])
    require(b"Apache License" in bodies["LICENSE"] and b"Version 2.0" in bodies["LICENSE"]
            and info["dataset"] == "china_a_share_1m_ohlcv" and info["dataset_schema_version"] == 1
            and info["volume_unit"] == "shares" and info["timezone"] == "Asia/Singapore"
            and info["session"] == "09:30-11:30 and 13:00-15:00" and info["frequency"] == "1m"
            and info["timestamp_storage"] == "timezone-naive", "Changed declared units or source")

    def rows(name):
        return csv.DictReader(io.StringIO(bodies["metadata/"+name+".csv"].decode("utf8")))

    coverage = {}
    for r in rows("coverage_by_instrument"):
        key = r["symbol"]+"."+r["exchange"]
        if key in dates:
            require(key not in coverage and r["file"] == record_path(key), "Duplicate or misplaced source")
            coverage[key] = r
    require(set(coverage) == {k for k, f in files.items() if f}, "Missing coverage row")
    selected = {(symbol, day) for symbol, days in dates.items() for day in days}
    calendar = {r["date"].replace("-", ""): r["calendar_status"] for r in rows("market_calendar")}
    require(all(calendar[d] == "trading_day" for _, d in selected), "Source calendar disagreement")
    missing = {}
    for r in rows("no_bar_day_classification"):
        key = r["symbol"]+"."+r["exchange"], r["date"].replace("-", "")
        if key in selected:
            require(key not in missing, "Conflicting published absence")
            missing[key] = r["classification"]
    return dict(source=pin(receipts), index=pin(coverage), reported_missing=sorted([*k, v] for k, v in missing.items()))


def capture(root, stage, *, authorization):
    import os

    dates, files, pages, _ = selection(root)
    targets = listed(files, stage)
    require(os.name == "nt" and root == STORE and stage > 1 and authorization == (INDEX, stage, len(targets)),
            "Wrong host, path or source scope")
    before = STEPS[stage-1]
    with _command_lock(root, "archive") as active:
        require(active, "Public data capture busy")
        earlier = inspect(root, stage-1)
        require(pin(earlier) == PROOFS[stage-1], "Earlier observations changed")
        require({p.name for p in (root / "minutes").iterdir()} == {pin(files[k]) for k in targets[:before]},
                "Unverified source attempt")
        budget = sum(files[symbol]["size"] for symbol in targets[before:])
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=httpx.Timeout(150, connect=20)) as client:
            for i, symbol in enumerate(targets[before:], before+1):
                time.sleep(2.2)
                record = files[symbol]
                body, version = retrieve(root, record, budget, client)
                observations = extract(body, symbol, dates[symbol])
                require(len(observations) == len(dates[symbol]), "Dropped original session")
                budget -= record["size"]
                if i <= 5 or i%10 == 0 or i == len(targets):
                    print("verified", i, "of", len(targets), "remaining bytes", budget, flush=True)
        require(budget == 0, "Unreconciled public file sizes")
    return inspect(root, stage)


def inspect(root, stage):
    dates, files, pages, refs = selection(root)
    sources = metadata(root, pages, dates, files)
    selected = listed(files, stage)
    items = []
    for name in selected:
        row = files[name]
        raw, ref = verify(root, row)
        require(name != FIRST or ref == INITIAL, "Different first observation")
        result = extract(raw, name, dates[name])
        items.append(dict(symbol=name, source=ref, record=pin(row), observations=result))
    if stage == 4:
        for name in sorted(k for k, value in files.items() if not value):
            items.append(dict(symbol=name, source=None, record=None,
                              observations=[dict(day=d, rows=0, grid="absent_symbol") for d in dates[name]]))
    return dict(host="quantitative", inputs=[CONTROL, DATES, INDEX, REVISION, pin(refs)], stage=stage,
                metadata=sources, records=items, **SAFETY)


def counts(data):
    rows = [x for r in data["records"] for x in r["observations"]]
    return dict(issuers=len(data["records"]), days=len(rows), grids=Counter(r["grid"] for r in rows),
                minutes=sum(r["rows"] for r in rows), positive=sum(bool(r.get("activity")) for r in rows),
                first=Counter(str(r.get("first")) for r in rows))


def parts(packet):
    """Bound the size of comparison-only packets. No source volume is copied."""
    current = []
    for row in packet["records"]:
        if current and sum(len(r["observations"]) for r in current)+len(row["observations"]) > 220:
            yield dict(host="quantitative", records=current, **SAFETY)
            current = []
        current.append(row)
    if current:
        yield dict(host="quantitative", records=current, **SAFETY)


def split(packet):
    header = {k: v for k, v in packet.items() if k != "records"}
    return dict(header, proof=pin(packet), ordered=[pin(part) for part in parts(packet)])


def publish_local(root, packet):
    from scripts.audit_cn_statement_timeline import persist

    directory = root / "profiles"
    require(packet["host"] == "quantitative" and pin(packet) == PROOFS[packet["stage"]], "Unverified capture")
    meta = split(packet)
    for part, key in zip(parts(packet), meta["ordered"], strict=True):
        require(persist(directory, part) == key, "Changed block")
    require(persist(directory, meta) == pin(meta), "Changed metadata")
    return pin(meta)


def report(root=STORE, *, stage, save=False):
    packet = inspect(root, stage)
    proof = pin(packet)
    require(proof == PROOFS[stage], "Different original observations")
    meta = split(packet)
    if save:
        require(publish_local(root, packet) == pin(meta), "Different verification record")
    return dict(proof=proof, index=pin(meta), counts=counts(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--stage", type=int, choices=tuple(STEPS), required=True)
    cli.add_argument("--root", type=Path, default=STORE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
