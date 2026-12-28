"""Offline evidence for the separate historical 000043.XSHE source and frozen controls."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import time
from urllib.parse import urljoin, urlsplit

import httpx

from scripts.audit_cn_statement_timeline import persist
from scripts.cn_monthly_minute_source import (
    BASE, CLOCK, DATES, DOMAIN, RESERVE, SAFETY, STORE, _command_lock, integrity, pin, require, selection, utc,
    write_json,
)


ROOT = BASE / "cn-monthly-minute-alternate-20261228"
REPO = "adrianteller8838/StockChina-Minute"
API = DOMAIN+"/api/datasets/"+REPO
PILOT = "000043.SZ"
DAYS = ["20120130", "20120131", "20120314", "20120315", "20121022", "20121023"]
META = "37fdea794d0defd9a09cc2cbf9d3c084f0c6da037d86b90db72f0b5f1abf4478"
REV = "dc0aab6652a63cd1a6e3997b988663175b476428"
LIMIT = 110*2**20
CLOCK_240 = CLOCK[1:]


def csv_name(symbol):
    require(re.fullmatch(r"[0-9]{6}\.(SZ|SH)", symbol), "Incorrect security")
    return symbol[:6]+(".XSHE.csv" if symbol.endswith("SZ") else ".XSHG.csv")


def catalog(root):
    where = root / "metadata"
    attempt, receipt = [json.loads((where / (k+".json")).read_bytes()) for k in ("attempt", "receipt")]
    raw = (where / "public.json").read_bytes()
    require(attempt["url"] == API+"?blobs=true" and datetime.fromisoformat(attempt["start"]) <=
            datetime.fromisoformat(receipt["end"]) and receipt["status"] == 200 and len(raw) == receipt["size"]
            and sha256(raw).hexdigest() == receipt["digest"] == META, "Changed alternate catalog")
    data = json.loads(raw)
    require(data["sha"] == REV and data["id"] == REPO and data["gated"] is data["private"] is False
            and data["cardData"]["license"] == "mit", "Changed repository, access or declaration")
    names = {r["rfilename"]: r for r in data["siblings"]}
    require(len(names) == len(data["siblings"]), "Repeated source entry")
    return names, pin([attempt, receipt])


def metadata(root):
    require(root == ROOT and os.name == "nt" and shutil.disk_usage(BASE).free > RESERVE+LIMIT, "Wrong owner or space")
    where = root / "metadata"
    where.mkdir(parents=True, exist_ok=False)
    url = API+"?blobs=true"
    write_json(where/"attempt.json", dict(url=url, start=utc()))
    with httpx.Client(trust_env=False, follow_redirects=False, timeout=60) as client:
        with client.stream("GET", url, headers={"Accept-Encoding": "identity"}) as r:
            write_json(where/"status.json", dict(status=r.status_code, at=utc()))
            require(r.status_code == 200 and str(r.url) == url and "application/json" in r.headers["content-type"]
                    and r.headers.get("content-encoding", "identity") == "identity", "Catalog unavailable")
            raw = bytearray()
            for b in r.iter_raw(chunk_size=65536):
                require(len(raw)+len(b) <= 8*2**20, "Oversized catalog")
                raw.extend(b)
    with (where/"public.json").open("xb") as fp:
        fp.write(raw)
    result = dict(status=200, size=len(raw), digest=sha256(raw).hexdigest(), end=utc())
    write_json(where/"receipt.json", result)
    return json.loads(raw), result


def endpoint(item):
    name = item["rfilename"]
    require((name == "README.md" or re.fullmatch(r"[0-9]{6}\.X(SHE|SHG)\.csv", name))
            and 0 < item["size"] <= LIMIT, "Unrecognized public object")
    return DOMAIN+"/datasets/"+REPO+"/resolve/"+REV+"/"+name


def safe_redirect(url):
    parts = urlsplit(url)
    require(parts.scheme == "https" and not parts.fragment and (
        parts.netloc == "huggingface.co" and parts.path.startswith("/api/resolve-cache/datasets/"+REPO+"/"+REV+"/")
        or parts.netloc == "us.aws.cdn.hf.co" and parts.path.startswith("/xet-bridge-us/")),
        "Unexpected public destination")
    return parts.netloc


def obtain(root, row, budget, client):
    url = endpoint(row)
    place = root / "source" / pin(row)
    require(not place.exists() and shutil.disk_usage(root).free >= RESERVE+budget and budget >= row["size"],
            "Previous request or insufficient disk budget")
    place.mkdir(parents=True, exist_ok=False)
    write_json(place / "attempt.json", dict(url=url, key=pin(row), started=utc()))
    route = []
    for _ in range(4):
        with client.stream("GET", url, headers={"Accept-Encoding": "identity"}) as response:
            status = response.status_code
            route.append([urlsplit(url).netloc, status])
            write_json(place / "route.json", dict(steps=route, when=utc()))
            if status in (301, 302, 303, 307, 308):
                url = urljoin(url, response.headers["location"])
                if safe_redirect(url) == "us.aws.cdn.hf.co":
                    require(response.headers.get("x-linked-etag", "").strip('"') == row["lfs"]["sha256"],
                            "Different linked version")
                continue
            require(status == 200 and response.headers.get("content-encoding", "identity") == "identity"
                    and not response.history, "Archive not available")
            size, digest = 0, sha256()
            with (place / "body.bin").open("xb") as file:
                for chunk in response.iter_raw(chunk_size=2**17):
                    size += len(chunk)
                    require(size <= row["size"], "Oversized source")
                    digest.update(chunk)
                    file.write(chunk)
            require(size == row["size"], "Short archive")
            write_json(place / "receipt.json", dict(size=size, digest=digest.hexdigest(), route=route, at=utc()))
            return reopen(root, row)
    require(False, "Exceeded public redirect limit")


def reopen(root, row):
    place = root / "source" / pin(row)
    start, route, receipt = [json.loads((place / (k+".json")).read_bytes()) for k in ("attempt", "route", "receipt")]
    times = [datetime.fromisoformat(t) for t in (start["started"], route["when"], receipt["at"])]
    require(start["url"] == endpoint(row) and start["key"] == pin(row) and route["steps"] == receipt["route"]
            and 1 <= len(route["steps"]) <= 4 and route["steps"][0][0] == "huggingface.co"
            and route["steps"][-1][1] == 200 and all(r[1] in (301, 302, 303, 307, 308) for r in route["steps"][:-1])
            and all(t.utcoffset() is not None for t in times) and sorted(times) == times,
            "Invalid observation or archive route")
    raw = (place / "body.bin").read_bytes()
    require(receipt["size"] == row["size"] and integrity(raw, row) == receipt["digest"], "Changed alternate body")
    return raw, pin([start, route, receipt])


CATALOG = "560a2b7adb621cb6c482b7676dd24368e9902de6801cae996a696a04281c1e5f"
CARD = "94229350156d90e192fe38fc79d660684b97d414e223daf181de6386df934d56"
FIRST = "332c58eee888c434ed0bc95e71a3249e3da55bebba671232b98cb1b1420591c4"


def checked(root):
    index, ver = catalog(root)
    require(ver == CATALOG and len(index) == 1452 and sum(bool(re.fullmatch(r"[0-9]{6}\.XSHE\.csv", k)) for k in index)
            == 1450, "Changed actual archive coverage")
    card, saved = reopen(root, index["README.md"])
    require(saved == CARD and b"license: mit" in card and b"Trading halt flag" in card, "Different source note")
    dates, _, _, _ = selection(root.parent / STORE.name)
    available = {name: index[csv_name(name)] for name in dates if csv_name(name) in index}
    require(len(available) == 105 and all(s.endswith(".SZ") for s in available) and dates[PILOT] == DAYS and
            available[PILOT]["lfs"]["sha256"] == FIRST and available[PILOT]["size"] == 90862548,
            "Different initial history")
    return dates, available


def initial(root, *, approval):
    require(os.name == "nt" and root == ROOT and approval == (PILOT, FIRST, 90862548), "Wrong initial scope")
    with _command_lock(root, "csv") as active:
        require(active, "Source busy")
        _, items = checked(root)
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=httpx.Timeout(160, connect=20)) as client:
            return obtain(root, items[PILOT], items[PILOT]["size"], client)


ORIGINAL = "41b9c1406ff3c2d26606e5d35dc6818fdd9a72b09ad7740570e3b5f0d01ae4a1"
HEADER = b",open,close,high,low,volume,money,avg,high_limit,low_limit,pre_close,paused,factor"
PILOT_PROOF = "77c64d6e465b966d8ce56e07ac299358587d307b8226612e65a186a8cbe18114"


def field(raw):
    if not raw:
        return None
    require(re.fullmatch(rb"[0-9]{1,18}(?:\.[0-9]{1,18})?", raw), "Unknown volume or pause representation")
    return Decimal(raw.decode("ascii"))


def summary(symbol, day, values):
    if not values:
        return dict(day=day, grid="missing", rows=0)
    clocks = [t for t, _, _ in values]
    require(all(p in (0, 1, None) for _, _, p in values), "Unknown pause value")
    positive = sorted(set(t for t, v, _ in values if v is not None and v > 0))
    missing = sum(v is None for _, v, _ in values)
    fractional = sum(v is not None and v != int(v) for _, v, _ in values)
    duplicate = len(clocks)-len(set(clocks))
    unexpected = sorted(set(clocks)-set(CLOCK_240))
    tag = ("duplicate" if duplicate else "unordered" if clocks != sorted(clocks) else "other" if unexpected
           else "complete" if tuple(clocks) == CLOCK_240 else "partial")
    total = None if missing or fractional else pin([symbol, day, sum(int(v) for _, v, _ in values)])
    return dict(day=day, grid=tag, rows=len(values), duplicate=duplicate, unexpected=unexpected, missing=missing,
                fractional=fractional, total=total, activity=len(positive), zero=sum(v == 0 for _, v, _ in values),
                positive=hex(sum(1 << (t-570) for t in positive)), paused=sum(p == 1 for _, _, p in values),
                pause_missing=sum(p is None for _, _, p in values),
                paused_active=sum(p == 1 and v is not None and v > 0 for _, v, p in values),
                first=positive[0] if positive else None, last=positive[-1] if positive else None,
                before_1030=sum(t < 630 for t in positive), at_1030=630 in positive)


def extract(raw, symbol, days, *, compute=summary):
    import io

    csv_name(symbol)
    require(days and sorted(set(days)) == days and all(re.fullmatch("[0-9]{8}", s) and
            "20100101" <= s <= "20201231" for s in days), "Not an original historical date")
    by_day = {date.fromisoformat(s).isoformat().encode("ascii"): [] for s in days}
    body = io.BytesIO(raw)
    require(body.readline().rstrip(b"\r\n") == HEADER, "Unexpected public CSV columns")
    for line in body:
        key = line[:10]
        if key not in by_day:
            continue
        require(len(line) < 4096 and b'"' not in line, "Different selected row format")
        cols = line.rstrip(b"\r\n").split(b",")
        require(len(cols) == 13 and re.fullmatch(rb"[0-9-]{10} [0-9]{2}:[0-9]{2}:00", cols[0]),
                "Unexpected selected fields or clock")
        stamp = datetime.fromisoformat(cols[0].decode("ascii"))
        pos = stamp.hour*60+stamp.minute
        require(570 <= pos <= 690 or 780 <= pos <= 900, "Unexpected session")
        by_day[key].append((pos, field(cols[5]), field(cols[11])))
        require(len(by_day[key]) <= 500, "Unexpected row count")
    return [compute(symbol, d, group) for d, group in zip(days, by_day.values(), strict=True)]


def inspect(root):
    days, files = checked(root)
    raw, source = reopen(root, files[PILOT])
    require(source == ORIGINAL and days[PILOT] == DAYS, "Changed first source")
    result = extract(raw, PILOT, DAYS)
    return dict(host="quantitative", inputs=[META, REV, CATALOG, CARD, DATES, FIRST, source],
                symbol=PILOT, records=result, **SAFETY)


NAMES = (
    "000007.SZ", "000012.SZ", "000018.SZ", "000033.SZ", "000043.SZ",
    "000409.SZ", "000413.SZ", "000509.SZ", "000520.SZ", "000546.SZ",
    "000558.SZ", "000566.SZ", "000594.SZ", "000629.SZ", "000677.SZ",
    "000751.SZ", "000820.SZ", "000863.SZ", "000885.SZ", "000889.SZ",
    "000900.SZ", "000931.SZ", "000995.SZ", "002070.SZ", "002095.SZ",
    "002111.SZ", "002211.SZ", "002260.SZ", "002266.SZ", "002272.SZ",
    "002436.SZ", "002455.SZ", "002514.SZ", "002523.SZ", "002527.SZ",
    "002542.SZ", "002596.SZ", "002629.SZ", "002673.SZ", "002674.SZ",
    "002679.SZ", "002686.SZ", "002691.SZ", "002696.SZ", "002703.SZ",
)
PRIORITY = [PILOT, "000751.SZ", "000820.SZ", "000409.SZ", "002691.SZ"]
LIST = "7c0771253a371fee4134d71f22ae8c7591302fe70086628a2fc349c396fd39d5"
ORDER = "424f12a2273b4d247a6b792015b7d1aa15ee9ed45573dd08ff86d2c7b636f2c5"
SIZES = {1: 1, 2: 5, 3: 45}
PROOFS = {1: PILOT_PROOF, 2: "b3eeecc17ab399bc225136a3abd5236ecdadb8fd6e98ad066f36e5bed1b0d17a", 3: "6b880093ab79a39f821f7410f904333f98393f2f7d550e884f0054dee0afbb7d"}


def ordered(root):
    dates, files = checked(root)
    names = PRIORITY+sorted(set(NAMES)-set(PRIORITY))
    require(tuple(sorted(set(names))) == NAMES and pin(NAMES) == LIST and len(NAMES) == len(names) == 45
            and all(s in files and files[s]["size"] <= 104535899 and files[s]["lfs"]["size"] == files[s]["size"]
                    for s in names)
            and sum(files[s]["size"] for s in names) == 3923733943 and sum(len(dates[s]) for s in names) == 227
            and pin([[s, files[s], dates[s]] for s in names]) == ORDER, "Different secondary selection")
    return names, files, dates


def project(root, stage):
    require(type(stage) is int and stage in SIZES, "Wrong source step")
    pilot = inspect(root)
    require(pin(pilot) == PILOT_PROOF, "Different pilot profile")
    if stage == 1:
        return pilot
    names, files, dates = ordered(root)
    results = [dict(symbol=PILOT, record=pin(files[PILOT]), version=ORIGINAL, observations=pilot["records"])]
    for code in names[1:SIZES[stage]]:
        raw, version = reopen(root, files[code])
        results.append(dict(symbol=code, record=pin(files[code]), version=version, observations=extract(raw, code, dates[code])))
    return dict(host="quantitative", inputs=[PILOT_PROOF, LIST, ORDER], stage=stage, records=results, **SAFETY)


def capture(root, stage, *, approval):
    require(os.name == "nt" and root == ROOT and type(stage) is int and stage in (2, 3)
            and approval == (ORDER, stage, SIZES[stage]), "Wrong public source or count")
    with _command_lock(root, "csv") as active:
        require(active and pin(project(root, stage-1)) == PROOFS[stage-1], "Source busy or different previous check")
        names, files, dates = ordered(root)
        earlier, current = SIZES[stage-1], SIZES[stage]
        index, _ = catalog(root)
        require({p.name for p in (root/"source").iterdir()} ==
                {pin(files[s]) for s in names[:earlier]} | {pin(index["README.md"])}, "Previous attempt or extra file")
        budget = sum(files[k]["size"] for k in names[earlier:current])
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=httpx.Timeout(240, connect=20)) as client:
            for i, symbol in enumerate(names[earlier:current], earlier+1):
                time.sleep(2.2)
                raw, _ = obtain(root, files[symbol], budget, client)
                observations = extract(raw, symbol, dates[symbol])
                require(len(observations) == len(dates[symbol]), "Different dates")
                budget -= files[symbol]["size"]
                if i <= 5 or i%5 == 0:
                    print("verified", i, "of", current, "remaining", budget, flush=True)
        require(not budget, "Unreconciled byte total")
    return project(root, stage)


def counts(doc):
    days = doc["records"] if "symbol" in doc else [v for s in doc["records"] for v in s["observations"]]
    return dict(days=len(days), grids=Counter(v["grid"] for v in days),
                activity=Counter(str(v.get("first")) for v in days),
                rows=sum(v["rows"] for v in days), **{k: sum(r.get(k, 0) for r in days) for k in
                ("fractional", "missing", "paused", "pause_missing", "paused_active", "duplicate")})


def report(root=ROOT, *, stage=1, save=False):
    doc = project(root, stage)
    require(pin(doc) == PROOFS[stage], "Changed original identifier")
    if save:
        persist(root / "checks", doc)
    return dict(proof=PROOFS[stage], counts=counts(doc), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=ROOT)
    cli.add_argument("--stage", type=int, choices=tuple(SIZES), default=1)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
