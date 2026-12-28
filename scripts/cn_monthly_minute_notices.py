"""Audit actual trading interruptions on the fixed dates. Offline CLI only."""
from __future__ import annotations

import argparse
from datetime import date, time
import json
import os
from pathlib import Path
import re
from time import sleep

import httpx

from scripts.cn_monthly_minute_source import BASE, SAFETY, _command_lock
from scripts.cn_monthly_third_feed import read, single
from scripts.report_cn_dated_repairs import persist
from scripts.report_cn_halt_memos import MEMO, memo_labels, norm, pin, require


ROOT = BASE / "cn-monthly-minute-notices-20261228"
SCOPE = "37bae0fa099e4cabfc3556ccf472f74930f7e54c5e6acffaf9ff9c93c0a06372"
REGISTER = (
    ("000820.SZ", "20130426", 17),
    ("002691.SZ", "20120731", 1),
    ("000751.SZ", "20140806", 20),
    ("002459.SZ", "20100810", 1),
    ("002514.SZ", "20101203", 1),
    ("002596.SZ", "20110707", 1),
    ("002673.SZ", "20120503", 1),
    ("603123.SH", "20120503", 1),
    ("002674.SZ", "20120507", 1),
    ("603333.SH", "20120507", 1),
    ("002679.SZ", "20120605", 1),
    ("002686.SZ", "20120703", 1),
    ("000863.SZ", "20120803", 14),
    ("002696.SZ", "20120905", 1),
    ("002703.SZ", "20121102", 1),
    ("002211.SZ", "20130402", 10),
    ("600751.SH", "20130604", 24),
    ("601155.SH", "20151204", 1),
    ("000520.SZ", "20151218", 25),
    ("600733.SH", "20180927", 29),
    ("601975.SH", "20190108", 1),
    ("600610.SH", "20200817", 50),
    ("000995.SZ", "20201216", 36),
)
LIMIT = 34


def task(symbol, day, number):
    starts = [n for s, d, n in REGISTER if (s, d) == (symbol, day)]
    require(len(starts) == 1, "Unknown notice date")
    start, = starts
    bound = 3 if symbol in ("600751.SH", "600610.SH") else 1
    require(type(number) is int and number > 0 and abs(number-start) <= bound, "Page outside registered range")
    return [symbol[:6], day, day, "label", MEMO+symbol[:6]+f"/bw_{number}.shtml"]


def entry(root, job):
    return root / "source" / pin(job)


def content(raw, symbol, day):
    from lxml import etree

    html = raw.decode("gb18030", errors="replace")
    headings = memo_labels(html, symbol, day)
    body = etree.HTML(html, parser=etree.HTMLParser(no_network=True))
    rows = body.xpath("//tr[td[@class='e1'] and td[@class='e2']]")
    dates = []
    items = []
    for row in rows:
        dt = norm("".join(row.xpath("./td[@class='e1']//text()")))
        if not re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}", dt):
            continue
        dt = date.fromisoformat(dt).strftime("%Y%m%d")
        dates.append(dt)
        if dt != day:
            continue
        caption = norm("".join(row.xpath("./td[@class='e2']//text()")))
        extra = row.getnext()
        linked = extra is not None and re.fullmatch(r"tr[0-9]+", row.get("id", "")) and extra.get("id") == "more"+row.get("id")[2:]
        require(linked or "\u505c\u724c" not in caption, "No linked body for halt heading")
        value = norm("".join(extra.xpath("./td[@class='e1']//text()"))) if linked else ""
        items.append((caption, value))
    require(dates and [norm(v) for v in headings] == [t for t, _ in items], "Different memo row linkage")
    links = sorted({int(i) for i in re.findall(r"bw_([1-9][0-9]*)\.shtml", html)})
    return (min(dates), max(dates)), links, items


SELECTION = "fe0ebb1cec25aa3dc792740eba2640dfb091a742a7e71103d8c6fa1f95f0bfb1"


def pages(root, *, client=None):
    require(pin(REGISTER) == SELECTION, "Different notice dates")
    wanted = set()
    rows = []
    for s, d, first in REGISTER:
        step = None
        for i in range(4 if s in ("600751.SH", "600610.SH") else 2):
            current = first + i * (step or 0)
            job = task(s, d, current)
            folder = entry(root, job)
            require(folder not in wanted and len(wanted) < LIMIT, "Repeated request or budget exceeded")
            wanted.add(folder)
            if client is not None and i:
                sleep(2.2)
                raw, ref = single(root, job, client, resolve=entry)
            else:
                raw, ref = read(root, job, resolve=entry)
            (a, b), links, items = content(raw, s, d)
            rows.append((s, d, current, ref, a, b, items))
            direction = -1 if d <= a else 1 if d >= b else 0
            if not direction or (step and direction != step) or current+direction not in links:
                break
            step = direction
    require(set((root / "source").iterdir()) == wanted, "Unknown archive entries")
    return rows


def capture(root, *, authorization, stage):
    require(root == ROOT and os.name == "nt" and type(stage) is int and stage in (1, 2, 3)
            and authorization == (SELECTION, stage, LIMIT), "Unregistered memo request")
    with _command_lock(root, "public") as active:
        require(active, "Memo observation busy")
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=40) as client:
            if stage == 3:
                return pages(root, client=client)
            data = []
            for i, (symbol, day, number) in enumerate(REGISTER[:3] if stage == 1 else REGISTER):
                job = task(symbol, day, number)
                if stage == 2 and i < 3:
                    raw, _ = read(root, job, resolve=entry)
                else:
                    sleep(2.2)
                    raw, _ = single(root, job, client, resolve=entry)
                data.append(content(raw, symbol, day))
            return data


PROOF = "7009fbebb146763683a9f921adbd33e0a6b76d407e71c016b773cdcf6430ad7f"
CLOCK = r"([0-9]{1,2})\u65f6([0-9]{1,2})\u5206(?:([0-9]{1,2})\u79d2)?"


def second(groups):
    h, m, s = groups
    require(0 <= int(h) < 24 and 0 <= int(m) < 60 and 0 <= int(s or 0) < 60, "Invalid notice time")
    t = time(int(h), int(m), int(s or 0))
    return t.hour*3600+t.minute*60+t.second, bool(s)


def extract(symbol, day, heading, body):
    """Read only dated, linked actual interruptions. Keep date-only separate."""
    if not body or ("\u505c\u724c" not in heading and "\u5f00\u59cb\u6682\u505c" not in body and "\u5b9e\u65bd\u4e34\u65f6\u505c\u724c" not in body):
        return None
    require(re.fullmatch("[0-9]{6}[.](SH|SZ)", symbol), "Unexpected security identifier")
    ref = date.fromisoformat(day)
    when = ref.strftime("%Y\u5e74%m\u6708%d\u65e5")
    short = f"{ref.year}\u5e74{ref.month}\u6708{ref.day}\u65e5"
    sh = symbol.endswith(".SH")
    exchange = "\u4e0a\u6d77\u8bc1\u5238\u4ea4\u6613\u6240" if sh else "\u6df1\u5733\u8bc1\u5238\u4ea4\u6613\u6240"
    signed = body.endswith(tuple(exchange+k for k in (when, short)))
    mark = dict(heading=pin(heading), body=pin(body), signed=signed)
    if f"\u8bc1\u5238\u4ee3\u7801:{symbol[:6]})\u4e8e{short}\u4e34\u65f6\u505c\u724c,\u5f85\u516c\u53f8\u901a\u8fc7\u6307\u5b9a\u5a92\u4f53\u62ab\u9732\u76f8\u5173\u516c\u544a\u540e\u590d\u724c" in body and signed:
        return dict(mark, missing_time=True)
    code = re.escape("("+symbol[:6]+")")
    if sh:
        pattern = ("\u672c\u6240\u51b3\u5b9a,\u81ea"+when+CLOCK+r"\u5f00\u59cb\u6682\u505c[^(),\u3002]{1,18}"+code+"\u4ea4\u6613,\u81ea"+when+CLOCK+"\u8d77\u6062\u590d\u4ea4\u6613")
        expected = "\u5f00\u59cb\u6682\u505c" in body and "\u8d77\u6062\u590d\u4ea4\u6613" in body
    else:
        pattern = code+r"\u76d8\u4e2d[^\u3002]{1,190}\u672c\u6240\u81ea\u4eca\u65e5"+CLOCK+"\u8d77\u5bf9\u8be5\u80a1\u5b9e\u65bd\u4e34\u65f6\u505c\u724c,\u4e8e"+CLOCK+"\u590d\u724c"
        expected = "\u8d77\u5bf9\u8be5\u80a1\u5b9e\u65bd\u4e34\u65f6\u505c\u724c" in body
    if not expected:
        return None
    matches = re.findall(pattern, body)
    require(len(matches) == 1 and body.count("\u8d77\u6062\u590d\u4ea4\u6613" if sh else "\u8d77\u5bf9\u8be5\u80a1\u5b9e\u65bd\u4e34\u65f6\u505c\u724c") == 1,
            "Unresolved dated statement "+symbol)
    require(not re.search(exchange+r"[0-9]{4}\u5e74[0-9]+\u6708[0-9]+\u65e5$", body) or signed, "Mismatched exchange date")
    a, stated = second(matches[0][:3])
    b, ended = second(matches[0][3:])
    require(34200 <= a < b <= 54000, "Notice outside regular time range")
    return dict(mark, missing_time=False, start=a, end=b, start_seconds=stated, end_seconds=ended)


def combine(items):
    periods = {}
    for row in items:
        if row["missing_time"]:
            continue
        k = row["start"], row["end"], row["start_seconds"], row["end_seconds"]
        periods.setdefault(k, []).append(row)
    timed = [dict(start=k[0], end=k[1], start_seconds=k[2], end_seconds=k[3],
                  signed=sum(r["signed"] for r in v), copies=len(v), bodies=len({r["body"] for r in v}))
             for k, v in sorted(periods.items())]
    conflict = any(a["end"] > b["start"] for a, b in zip(timed, timed[1:]))
    return dict(periods=timed, conflict=conflict, signed=bool(timed) and all(r["signed"] for r in timed),
                date_only=sum(r["missing_time"] for r in items), evidence=items)


def inspect(root):
    raw = pages(root)
    records = []
    for symbol, day, _ in REGISTER:
        receipts, all_items = [], []
        for s, d, n, ref, low, high, items in raw:
            if (symbol, day) != (s, d):
                continue
            receipts.append(dict(number=n, first=low, last=high, receipt=ref, rows=len(items)))
            for index, (heading, body) in enumerate(items):
                notice = extract(s, d, heading, body)
                if notice:
                    all_items.append(dict(page=n, row=index, **notice))
        records.append(dict(symbol=symbol, day=day, pages=receipts, **combine(all_items)))
    return dict(host="quantitative", inputs=[SCOPE, SELECTION], records=records, **SAFETY)


def counts(doc):
    rows = doc["records"]
    times = [t for r in rows for t in r["periods"]]
    return dict(records=len(rows), pages=sum(len(r["pages"]) for r in rows),
                timed=sum(bool(r["periods"]) for r in rows), signed=sum(r["signed"] for r in rows),
                date_only=sum(bool(r["date_only"]) for r in rows), intervals=len(times),
                copies=sum(t["copies"] for t in times), signed_copies=sum(t["signed"] for t in times),
                conflicts=sum(r["conflict"] for r in rows), starts=sum(t["start_seconds"] for t in times),
                nonzero=sum(t["start"] % 60 != 0 for t in times), ends=sum(t["end_seconds"] for t in times))


def report(root=ROOT, *, save=False):
    doc = inspect(root)
    require(pin(doc) == PROOF, "Different archived notice")
    if save:
        persist(root / "checks", doc)
    return dict(proof=PROOF, counts=counts(doc), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=ROOT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
