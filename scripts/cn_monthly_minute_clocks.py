"""Verify one dated secondary exchange reproduction without overwriting the earlier halt calendar."""
from __future__ import annotations

import argparse
from datetime import time
import json
import os
from pathlib import Path
import re

import httpx

from scripts.cn_monthly_minute_source import BASE, SAFETY, STORE, _command_lock
from scripts.cn_monthly_third_feed import read, single
from scripts.report_cn_halt_memos import MEMO, memo_labels, norm, pin, require
from scripts.report_cn_monthly_minute_volume import boundaries, load, persist, received, ticks
from scripts.report_cn_monthly_minute_boundaries import PROOF as INTERVALS, trace


CODE, DAY = "600455.SH", "20120703"
JOB = [CODE[:6], DAY, DAY, "label", MEMO+CODE[:6]+"/bw_14.shtml"]
ROOT = BASE / "cn-monthly-minute-600455-20261228"
VERSION = "f68e92bc9deda88ff77f904cedc8fc8070ac57c54b0110961455b68c1a88cba3"
SOURCE = "447484908071676255758ec6641da05529098c20599e9ba94fdbc1aac3751e03"
PROOF = "d23648af6ca8299ff5fc59e30aaef9c082293be9a93bba09590bbbde40c5131d"


def entry(root, job):
    require(job == JOB, "Unregistered clock observation")
    return root / "source" / pin(job)


def capture(root, *, approval):
    require(root == ROOT and os.name == "nt" and approval == (CODE, DAY, JOB[-1]), "Unexpected collection request")
    with _command_lock(root, "public") as active:
        require(active, "Clock observation busy")
        with httpx.Client(timeout=45, follow_redirects=False, trust_env=False) as client:
            return single(root, JOB, client, resolve=entry)


def announcement(text):
    """Require the historical code, full date and two observed clock statements on the same line."""
    line = norm(text)
    m = re.findall(r"\u81ea2012\u5e7407\u670803\u65e5([0-9]{2})\u65f6([0-9]{2})\u5206\u5f00\u59cb\u6682\u505cNST\u535a\u901a\(600455\)\u4ea4\u6613,"
                   r"\u81ea2012\u5e7407\u670803\u65e5([0-9]{2})\u65f6([0-9]{2})\u5206\u8d77\u6062\u590d\u4ea4\u6613", line)
    require(len(m) == 1 and "\u4e0a\u6d77\u8bc1\u5238\u4ea4\u6613\u6240\u4ea4\u6613\u89c4\u5219" in line and "NST\u535a\u901a(600455)" in line,
            "Ambiguous dated halt notice")
    h, minute, end, last = map(int, m[0])
    start, stop = time(h, minute), time(end, last)
    require(time(9, 30) <= start < stop <= time(11, 30), "Unexpected morning period")
    return dict(first=start.isoformat(), last=stop.isoformat(),
                conditional="\u672c\u6240\u53ef\u5b9e\u65bd\u7b2c\u4e8c\u6b21\u505c\u724c" in line,
                exchange=line.endswith("\u4e0a\u6d77\u8bc1\u5238\u4ea4\u6613\u62402012\u5e7407\u670803\u65e5"))


def scan(html):
    from lxml import etree

    labels = memo_labels(html, CODE, DAY)
    root = etree.HTML(html, parser=etree.HTMLParser(no_network=True))
    original = root.xpath("//tr[td[@class='e1' and normalize-space(.)='2012-07-03']]")
    require(len(original) == len(labels) and len(labels) > 0, "Wrong date or missing headings")
    evidence = []
    for header, row in zip(labels, original, strict=True):
        caption = norm("".join(row.xpath("./td[@class='e2']//text()")))
        require(caption == norm(header), "Different row linkage")
        if "\u76d8\u4e2d\u505c\u724c" not in caption:
            continue
        extra = row.getnext()
        require(re.fullmatch(r"tr[0-9]+", row.get("id", "")) and extra is not None
                and extra.get("id") == "more"+row.get("id")[2:], "Wrong linked announcement")
        body = norm("".join(extra.xpath("./td[@class='e1']//text()")))
        timing = announcement(body)
        require(timing["exchange"] == caption.startswith("\u4e0a\u6d77\u8bc1\u5238\u4ea4\u6613\u6240\u516c\u544a"), "Wrong announcement attribution")
        stated = re.findall(r"\u6062\u590d\u4ea4\u6613\u65e5:([0-9-]{10})", caption)
        evidence.append(dict(**timing, heading=pin(caption), body=pin(body), dated=stated,
                             different=any(d != "2012-07-03" for d in stated)))
    require(sum(x["exchange"] for x in evidence) == 1, "Missing exchange-attributed row")
    attributed, = [r for r in evidence if r["exchange"]]
    return dict(rows=len(original), notices=evidence, first=attributed["first"], last=attributed["last"],
                differences=sum(x["different"] for x in evidence),
                intervals=len({(r["first"], r["last"]) for r in evidence}))


def inspect(root):
    raw, version = read(root, JOB, resolve=entry)
    require(version == VERSION, "Changed public entry")
    doc = scan(raw.decode("gb18030", errors="replace"))
    return dict(host="quantitative", inputs=[VERSION], symbol=CODE, day=DAY, result=doc, **SAFETY)


def sensitivity(saved, labels, alternative):
    old = saved["intervals"]
    require(len(old) == 1 and (old[0]["start"], old[0]["end"]) == (34560, 36960) and saved["verified"]
            and saved["main"] and saved["robust"] and not saved["focus"], "Unexpected prior interval")
    replacement = [(time.fromisoformat(alternative["first"]), time.fromisoformat(alternative["last"]))]
    return trace(boundaries(replacement, labels), labels)


def compare(base):
    packet = load(base / ROOT.name / "page", SOURCE)
    require(packet["host"] == "quantitative" and (packet["symbol"], packet["day"]) == (CODE, DAY)
            and packet["inputs"] == [VERSION], "Different secondary observation")
    initial = load(base / STORE.name / "boundaries", INTERVALS)
    row, = [r for r in initial["records"] if (r["symbol"], r["day"]) == (CODE, DAY)]
    minute, = [v for item in received(base)["records"] for v in item["observations"]
               if item["symbol"] == CODE and v["day"] == DAY]
    updated = sensitivity(row, ticks(minute["positive"]), packet["result"])
    aggregate = {}
    for key in ("all", "monthly", "focus"):
        scope = [r for r in initial["records"] if r["verified"] and
                 (key == "all" or (r["main"] if key == "monthly" else r["focus"]))]
        rows = [updated if value is row else value for value in scope]
        aggregate[key] = dict(verified=len(scope), original=sum(r["robust"] for r in scope),
                              persistent=sum(r["robust"] for r in rows), literal=sum(r["literal"] for r in rows),
                              interior=sum(len(t["interior"]) for r in rows for t in r["intervals"]),
                              both=sum(len(t["both"]) for r in rows for t in r["intervals"]))
    return dict(host="server", inputs=[INTERVALS, SOURCE], previous=pin(row), minute=pin(minute), alternative=updated,
                counts=aggregate, **SAFETY)


def report(base=BASE, *, page=False, save=False):
    root = base / ROOT.name
    result = inspect(root) if page else compare(base)
    require(pin(result) == (SOURCE if page else PROOF), "Changed secondary time evidence")
    if save:
        persist(root / ("page" if page else "sensitivity"), result)
    return dict(proof=pin(result), counts=({k: result["result"][k] for k in
                ("rows", "first", "last", "intervals", "differences")} if page else result["counts"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--page", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
