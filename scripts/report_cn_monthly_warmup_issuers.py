"""Verify pre-2010 public statements of listing suspension. Offline command-line entry point."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import time

import httpx

from deepstock.data.store import digest, write_json
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_public_reports import parse_response
from scripts.report_cn_listing_dates import NOTES
from scripts.report_cn_listing_readings import available
from scripts.report_cn_turnover_suspensions import CALENDAR, PUBLIC, SAFETY, persist, pin, require


ROOT = "cn-listing-warmup-20261228"
CONFIRM = "https://static.cninfo.com.cn/finalpage/2008-10-14/44159334.PDF"
SCHEDULE = [
    ["000156.SZ", "20060413", "20080430", [1, 2], "https://disc.static.szse.cn/disc/disk01/finalpage/2008-04-30/4cb138ed-7a70-4268-8161-0d9a96f10e33.PDF"],
    ["000403.SZ", "20070427", "20090504", [1], "https://static.cninfo.com.cn/finalpage/2009-05-04/52034098.PDF"],
    ["000732.SZ", "20070511", "20080425", [1], "https://static.cninfo.com.cn/finalpage/2008-04-25/39118780.PDF"],
    ["000732.SZ", "20070511", "20081014", [3], CONFIRM],
]
LIMIT = 32 * 2**20
PLAN = "f6ac1b0c68ac0a8f8a559f047998b63f8cc2fdc418bbb97f0aad23cd613da269"
PROOF = "ab1961c564101e24e1cdd4d060fb204f2ecba95a912bc93e00b06085c77303d7"
ORIGINALS = [
    "eb02a05f6acebef4a1a911091f7ba8ccc6a756647592bee1018223c2e7e6381a",
    "bd72758b69a88d0f95f7af14e973896154537a03403d04f1c2b2315c11d6b176",
    "56ea2582b01e295c330e66571d42151c71f6de2f18279e7322d20d04c1df590f",
    "09518dcf986faea9465bc57c07760baebdffb341f4f88aa4ca8075941940af16",
]


def verify_plan():
    require(pin(SCHEDULE) == PLAN and len(SCHEDULE) == len({v[-1] for v in SCHEDULE}) == 4,
            "Different four public documents")
    for symbol, first, published, pages, url in SCHEDULE:
        key = NOTES[symbol]
        stamp = datetime.fromisoformat(published).date().isoformat()
        require(first == key[0] < published < "20100101" and "/finalpage/"+stamp+"/" in url
                and ((key[1] == published and key[2].split("#")[0] == url)
                     or (symbol == "000732.SZ" and url == CONFIRM and pages == [3])),
                "Wrong date or issuer")


def receipt(root, index):
    entry = SCHEDULE[index]
    pdf = root / (str(index)+".pdf")
    ref = json.loads(pdf.with_suffix(".json").read_bytes())
    request = json.loads(pdf.with_suffix(".attempt").read_bytes())
    require(request["plan"] == PLAN and request["source"] == entry[-1] == ref["source"]
            and ref["attempt"] == pin(request) and ref["status"] == 200
            and 0 < ref["size"] == pdf.stat().st_size <= LIMIT and ref["sha256"] == digest(pdf)
            and datetime.fromisoformat(request["started"]).utcoffset() is not None
            and datetime.fromisoformat(request["started"]) <= datetime.fromisoformat(ref["observed"]),
            "Unverified public receipt")
    parse_response(ref["status"], pdf.read_bytes())
    return pdf, ref


def collect(base, *, requested):
    """One explicit, ordered pass for the four checked originals. Never retry an attempted URL."""
    verify_plan()
    require(os.name == "nt" and requested == PLAN, "Unexpected collection scope")
    folder = base / ROOT
    with _command_lock(folder, "warmup") as active:
        require(active, "Collection in use")
        root = folder / "pdf"
        root.mkdir(exist_ok=True, parents=True)
        require(not list(root.iterdir()), "An earlier attempt exists")
        with httpx.Client(follow_redirects=False, timeout=90.0) as client:
            for i, entry in enumerate(SCHEDULE):
                require(shutil.disk_usage(root).free > 12*2**30 + LIMIT + 65536, "Low space")
                url = entry[-1]
                path = root / (str(i)+".pdf")
                time.sleep(1.25)
                request = dict(plan=PLAN, source=url, started=datetime.now(timezone.utc).isoformat())
                with path.with_suffix(".attempt").open("x", encoding="ascii") as f:
                    json.dump(request, f)
                raw = bytearray()
                with client.stream("GET", url) as response:
                    require(response.status_code == 200 and str(response.url) == url, "Refused or redirected request")
                    for part in response.iter_bytes(chunk_size=65536):
                        require(len(raw)+len(part) <= LIMIT, "Oversized response")
                        raw.extend(part)
                observed = datetime.now(timezone.utc).isoformat()
                parse_response(200, raw)
                with path.open("xb") as out:
                    out.write(raw)
                write_json(path.with_suffix(".json"), dict(source=url, observed=observed, status=200, size=len(raw),
                                                          sha256=digest(path), attempt=pin(request)))
                _, record = receipt(root, i)
                print("Verified", i+1, record["size"], flush=True)


CLAUSES = (
    "\u5df2\u4e8e2006\u5e744\u670813\u65e5\u88ab\u6df1\u5733\u8bc1\u5238\u4ea4\u6613\u6240\u6682\u505c\u4e0a\u5e02",
    "\u516c\u53f8\u80a1\u7968\u4e8e2007\u5e744\u670827\u65e5\u88ab\u6df1\u5733\u8bc1\u5238\u4ea4\u6613\u6240\u5b9e\u65bd\u6682\u505c\u4e0a\u5e02",
    "\u516c\u53f8\u80a1\u7968\u4e8e2007\u5e745\u670811\u65e5\u8d77\u88ab\u6682\u505c\u4e0a\u5e02",
    "\u672c\u516c\u53f8\u80a1\u7968\u81ea2007\u5e745\u670811\u65e5\u8d77\u88ab\u6682\u505c\u4e0a\u5e02",
)


def clause(i, layers):
    code, start, _, pages, _ = SCHEDULE[i]
    n = [2, 1, 8, 35][i]
    require(set(layers) == {"pdfium", "pypdf"} and all(len(v) == n and code[:6] in v[0] for v in layers.values()),
            "Unverified historical announcement or page count")
    a, b = [[layers[k][j-1] for j in pages] for k in ("pdfium", "pypdf")]
    expected = datetime.fromisoformat(start)
    label = f"{expected.year}\u5e74{expected.month}\u6708{expected.day}\u65e5"
    require(a == b and "".join(a).count(CLAUSES[i]) == 1 and label in CLAUSES[i],
            "Changed dated statement of suspension")
    return dict(clause=pin(CLAUSES[i]), location=pages, pages=n, readings=pin(a))


def inspect(base, cache):
    verify_plan()
    root = base / ROOT / "pdf"
    require({x.name for x in root.iterdir()} ==
            {str(i)+"."+ext for i in range(4) for ext in ("attempt", "pdf", "json")}, "Partial receipt set")
    rows, last = [], None
    for i, (code, start, stamp, pages, url) in enumerate(SCHEDULE):
        file, ref = receipt(root, i)
        begin = datetime.fromisoformat(json.loads(file.with_suffix(".attempt").read_bytes())["started"])
        require(ref["sha256"] == ORIGINALS[i] and (last is None or (begin-last).total_seconds() >= 1.25),
                "Different primary or request interval")
        last = datetime.fromisoformat(ref["observed"])
        layers, proof = available(file, ORIGINALS[i], cache, refresh=True)
        result = clause(i, layers)
        require(proof["complete"] and result["pages"] == proof["pages"], "Incomplete public file")
        rows.append(dict(code=code, effective=start, published=stamp, link=url, original=ORIGINALS[i],
                         receipt=pin(ref), observed=ref["observed"], nbytes=ref["size"], proof=pin(proof), **result))
    return dict(host="quantitative", inputs=[CALENDAR, PUBLIC, PLAN], records=rows,
                historical_delivery_verified=False, **SAFETY)


def report(base, cache, *, save=False):
    data = inspect(base, cache)
    require(pin(data) == PROOF, "Changed early issuer evidence")
    if save:
        require(persist(base / ROOT / "review", data) == PROOF, "Different saved assessment")
    rows = data["records"]
    return dict(proof=PROOF, documents=len(rows), pages=sum(r["pages"] for r in rows),
                size=sum(r["nbytes"] for r in rows), historical_delivery_verified=False, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
