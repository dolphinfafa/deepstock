"""Compare archived monetary totals on the 61 Shanghai gaps and their controls. Offline only."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal, localcontext
import json
import math
from pathlib import Path
import re

from scripts.cn_monthly_gap_reference import (
    KEYS, PERCENT, PROOF as PUBLIC, REQUESTS, ROOT, SAFETY, STORE, jobs, load, locate, observe, parse,
    persist, pin, read, require, selected, selection, verify,
)
from scripts.cn_monthly_minute_source import PHYSICAL, TERMS, dates_filter, minute


PROOF = "095eae620b4e2e7a5b5485c5eb2bcdef0324b71c767a6625def9d68d80dcf7f3"
UNIT = "metadata/source_provenance.json"


def provenance(raw):
    meta = json.loads(raw)
    fields = {"dataset": "china_a_share_1m_ohlcv", "dataset_schema_version": 1, "volume_unit": "shares",
              "turnover_unit": "CNY", "price_adjustment": "none", "frequency": "1m",
              "timestamp_storage": "timezone-naive", "timezone": "Asia/Singapore"}
    require(all(meta.get(k) == v for k, v in fields.items()), "Unverified minute amount or clock")
    return pin(meta)


def amounts(job, raw):
    """Verify the old lot receipt and distinguish amount from the adjacent rate and after-hours fields."""
    lots = parse(job, raw)
    if job[3] == "label":
        from lxml import html

        labels = []
        for tr in html.fromstring(raw.decode("gb18030")).xpath("//tr"):
            cells = ["".join(c.text_content().split()) for c in tr.xpath("./th|./td")]
            if cells and cells[0] == "\u65e5\u671f":
                labels.append(cells)
        require(len(labels) == 1 and len(labels[0]) == 11 and
                labels[0][7:] == ["\u6210\u4ea4\u91cf(\u624b)", "\u6210\u4ea4\u91d1\u989d(\u4e07)", "\u6362\u624b\u7387", "\u76d8\u540e\u91cf(\u624b)"],
                "Different public amount units or column order")
        return None
    require(job[3] == "daily" and lots and sorted(lots) == sorted(set(job[1:3])), "Incomplete public daily lots")
    result = {}
    for day, row in zip(lots, json.loads(raw.decode("gb18030"))[0]["hq"], strict=True):
        item = row[8]
        require(isinstance(item, str) and re.fullmatch(r"[0-9]+[.][0-9]{2}", item) and
                len(item) <= 18 and Decimal(item) > 0, "Unexpected public amount precision")
        result[day] = int(item.replace(".", ""))
    return lots, result


def token(symbol, day, unit, amount):
    require(unit in ("yuan", "hundreds") and isinstance(amount, Decimal) and amount.is_finite() and amount > 0,
            "Invalid cash unit or sum")
    digits = format(amount, "f")
    if "." in digits:
        digits = digits.rstrip("0").rstrip(".")
    return pin([symbol, day, unit, digits])


def classify(total, maximum, center, kind):
    require(kind in ("nearest", "floor") and type(center) is int and center > 0 and 0 < maximum <= total,
            "Unexpected amount interval")
    a, b = (-50, 50) if kind == "nearest" else (0, 100)
    low, high = Decimal(100*center+a), Decimal(100*center+b)
    if total >= low:
        return dict(direction="above" if total > high else "overlap")
    return dict(direction="below",
                largest="above" if low-total > maximum else "within" if high-total <= maximum else "straddles",
                certain=[p for p in PERCENT if (low-total)*100 > p*low],
                possible=[p for p in PERCENT if (high-total)*100 > p*high])


def summarize(symbol, day, rows, lots, public, old, versions):
    entries = [(t, q) for t, q, v in rows]
    earlier = observe(symbol, day, entries, printed=lots)
    require(all(old[k] == v for k, v in earlier.items()) and versions == old["versions"] and
            old["main"] == bool(earlier["missing"]), "Changed daily or minute identity, time, quantity or source")
    require(rows and all(type(v) is float and math.isfinite(v) and v >= 0 for _, _, v in rows),
            "Invalid observed turnover")
    values = [Decimal(str(v)) for _, _, v in rows]
    # Retain the full decimal exponent range of finite binary64 values and a day's summation carry.
    with localcontext() as ctx:
        ctx.prec = 680
        total, maximum = sum(values), max(values)
        require(total > 0 and type(public) is int and public > 0, "Missing observed or public amount")
        return dict(symbol=symbol, day=day, main=old["main"], original=pin(old), minutes=len(rows),
                    time_conflicts=[t for t, q, v in rows if bool(q) != bool(v)],
                    subfen=sum(v*100 != int(v*100) for v in values),
                    zero_shares=sum(q == 0 and v > 0 for _, q, v in rows),
                    zero_amount=sum(q > 0 and v == 0 for _, q, v in rows),
                    measured=token(symbol, day, "yuan", total), printed=token(symbol, day, "hundreds", Decimal(public)),
                    ranges={k: classify(total, maximum, public, k) for k in ("nearest", "floor")})


def project(raw, symbol, days):
    import pyarrow as pa
    import pyarrow.parquet as pq

    predicates = dates_filter(days)
    fields = [*TERMS, "turnover"]
    schema = pq.ParquetFile(pa.BufferReader(raw)).schema_arrow
    require(pa.__version__ == "27.0.0" and pa.Codec.is_available("zstd") and schema.names == PHYSICAL and
            schema.metadata == {b"dataset_schema_version": b"1"} and [str(schema.field(k).type) for k in fields] ==
            ["string", "string", "timestamp[us]", "int64", "double"], "Unexpected minute schema or reader")
    table = pq.read_table(pa.BufferReader(raw), columns=fields, filters=predicates, use_threads=False, pre_buffer=False)
    require(table.column_names == fields and 0 < table.num_rows <= 500*len(days), "Unexpected projection")
    result = {d: [] for d in days}
    for r in table.to_pylist():
        ts = r["timestamp"]
        d = ts.strftime("%Y%m%d")
        require(d in result and r["symbol"]+"."+r["exchange"] == symbol, "Wrong session or symbol")
        result[d].append((minute(ts), r["volume"], r["turnover"]))
    return result


def inspect(root):
    keys = selected(root)
    work = jobs(keys)
    require(pin(work) == REQUESTS, "Wrong historical requests")
    old = load(root / "checks", PUBLIC)
    prior = {(r["symbol"], r["day"]): r for r in old["records"]}
    require(len(prior) == len(old["records"]) == 116, "Different Shanghai sample")
    source = root.parent / STORE.name
    dates, files, pages, _ = selection(source)
    info, parent = verify(source, pages[UNIT])
    units = provenance(info)
    pages_seen, result = {}, []
    for (s, d, c), group in zip(keys, work, strict=True):
        for job in group:
            data, stamp = read(root, job, resolve=locate)
            contents = amounts(job, data)
            if job[3] == "label":
                require(s not in pages_seen, "Duplicate label page")
                pages_seen[s] = stamp
        lots, printed = contents
        subset = [c, d] if c else [d]
        require(list(printed) == subset and set(subset) <= set(dates[s]), "Different fixed sessions")
        body, ref = verify(source, files[s])
        for day, rows in project(body, s, subset).items():
            previous = prior.pop((s, day))
            require(previous["question"] == d and previous["main"] == (day == d), "Changed pairing")
            result.append(summarize(s, day, rows, lots, printed[day], previous, [pages_seen[s], stamp, ref]))
    require(not prior and len(pages_seen) == 60 and len(result) == 116, "Partial monetary review")
    return dict(host="quantitative", inputs=[KEYS, REQUESTS, PUBLIC], terms=[parent, units], records=result, **SAFETY)


def profile(rows):
    return dict(days=len(rows), **{k: sum(r[k] for r in rows) for k in
                ("minutes", "subfen", "zero_shares", "zero_amount")},
                directions={k: Counter(r["ranges"][k]["direction"] for r in rows) for k in ("nearest", "floor")})


def counts(rows):
    return {k: profile([r for r in rows if r["main"] is flag]) for k, flag in (("gaps", True), ("controls", False))}


def report(root=ROOT, *, save=False):
    doc = inspect(root)
    require(pin(doc) == PROOF, "Different monetary evidence")
    if save:
        persist(root / "turnover", doc)
    return dict(proof=PROOF, counts=counts(doc["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=ROOT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
