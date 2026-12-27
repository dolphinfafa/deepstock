"""Reconcile earlier C1 single-day controls and two contemporaneous issuer records. Offline only."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_listing_notices import receipt
from scripts.capture_cn_turnover_earlier import (
    FIVE, TARGET, THREE, available, collect as auction, sample,
)
from scripts.cn_band_announcements import historical
from scripts.cn_listing_directory import window
from scripts.cn_prior_text import cached
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_turnover_controls import band
from scripts.report_cn_turnover_intraday import (
    AREA, DEFAULT, FULL, INDICATORS, PAIRED, SAFETY, WINDOWS, batches, collect, common, load, measure,
    pair_check, pairing, pin, primary, require, shares, units,
)
from scripts.report_cn_turnover_precision import amount_check, digits

FIRST = "ce3cf88edd8b0291d2d1267bc6bb2da62840539d8cf49fdcf134c637783eeb28"
SIX = "e0fa094186135a632febd200c97215bb70cdbd376eb692b3fa3f902f8ad31933"
RANGES = {"600109": ("20140502", "20140611"), "600023": ("20141001", "20141103")}
SUBJECTS = {
    "600109": ("20140529", "20131231", 1294071702, 1294071702, "20141121"),
    "600023": ("20141027", "20140630", 790630120, 11837062387, "20150413"),
}
PAGES = {
    "64011637": ("600109", "20140512", 12, [25]),
    "64078974": ("600109", "20140529", 25, [19]),
    "1200283253": ("600023", "20141009", 13, [28]),
    "1200325461": ("600023", "20141024", 23, [14, 15]),
}


def printed(stamp):
    d = date.fromisoformat(stamp)
    return f"{d.year}\u5e74{d.month}\u6708{d.day}\u65e5"


def verify_document(doc, number, issuer, publication):
    c, release, conversion, table = PAGES[number]
    day, stated, floating, total, first = SUBJECTS[c]
    require((issuer, publication) == (c, release) and stated < release <= day < first
            and not any(doc["issues"].values()), "Unverified historical clock or document")
    a, b = [doc["pages"][k] for k in ("pdfium", "pypdf")]
    keys = [1, conversion] + table
    require(len(a) == len(b) >= max(keys) and all(norm(a[k - 1]) == norm(b[k - 1]) for k in keys),
            "Document readers disagree")
    heading, dates, *pages = [norm(a[i - 1]) for i in keys]
    text = "".join(pages)
    free_label = "\u65e0\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a1\u4efd" if c == "600109" else "\u65e0\u9650\u552e\u6761\u4ef6\u80a1\u4efd"
    require("\u4ee3\u7801:" + c in heading and "\u8f6c\u80a1\u671f\u9650" in dates and printed(first) + "\u81f3" in dates
            and printed(stated) in text and free_label + f"{floating:,}" in text
            and "\u80a1\u4efd\u603b\u6570" + f"{total:,}" in text, "Missing share or conversion evidence")
    return dict(issuer=c, issued=release, earlier=release < day, reference_date=stated, first_conversion=first,
                pages=keys, page_proof=pin([heading, dates, pages]))


def notices(base, refresh=False):
    root = base / AREA / "older"
    mapping, old = historical(base, set(RANGES))
    require(pin(old) == "222ad520da137837e9ac00b3369612679a49ebe226bbdc90951302bd5dc69b6b"
            and pin({k: sorted(v) for k, v in mapping.items()}) ==
            "8f3ab0953d96e2375317b3647b25decf84fb4536547a793011a754ca8ada7fd0", "Changed historical issuers")
    records, history = {}, {}
    for code, (a, b) in RANGES.items():
        org, = mapping[code]
        rows, refs, _ = window(root, code, org, a, b, None)
        records[code] = rows
        history.update(refs)
    require(pin(records) == "4a6b8a00b639062f60201f86d39072ab397abec0029186e39da7a7765a24881b"
            and pin(history) == "26ec9bee0484bdd91660bc066f348ee43f6afc420512c0dbf8333367b0afe959",
            "Different historical notice directory")
    selected = {Path(r[1]).stem: (r[1], [r[0], r[6], r[4]]) for rows in records.values() for r in rows
                if Path(r[1]).stem in PAGES and r[7] == "dated"}
    proofs, readings, out = {}, {}, {}
    require(selected.keys() == PAGES.keys(), "Missing earlier notice")
    for key, (name, fields) in selected.items():
        path, proofs[key] = receipt(root, name, fields, "pdf")
        doc, readings[key] = cached(path, proofs[key][0], root / "readings", refresh=refresh)
        out[key] = verify_document(doc, key, *fields[:2])
    require(pin(proofs) == "b14d1a05dfe682f259b8e71285d533c47429270490f0d4e58d3263c6e2c4c0a9"
            and pin(readings) == "67f6470f041e5bf8ffb7f9e957185ebe3ca802dd2ec0a4414d52526c606d0b74",
            "Changed original notices")
    return dict(pages=out, sources=proofs, readers=readings, history=history)


def compare_qty(q, unrestricted, rate, other, rate_f):
    require(type(q) is int and q >= 0, "Bad daily volume")
    base, free = digits(q, unrestricted, rate), digits(q, other, rate_f)
    span = common(shares(rate, unrestricted), shares(rate_f, other))
    if span is None:
        distance = "disjoint"
    else:
        distance = "below" if q < span[0] else "above" if q > span[1] else "inside"
    require((distance == "inside") == (base["inside"] and free["inside"]), "Wrong common interval")
    return dict(state=distance, primary=base["inside"], free=free["inside"],
                tie=base["tie"] or free["tie"])


def issue_check(day, code, qty, unrestricted, total, rate, second):
    start, reference, floating, capital, earliest = SUBJECTS[code]
    require(day == start and day < earliest and reference < day and rate > 0, "Wrong historical case")
    low, high = band(qty, rate, 4)
    return dict(float_same=unrestricted == floating, total_same=total == capital,
                before_conversion=day < earliest,
                implied="above" if low > floating else "below" if high < floating else "includes",
                official_fits=digits(qty, floating, rate)["inside"],
                alternate_fits=digits(second, floating, rate)["inside"])


def observation(row, other, info, calls):
    day, label, code, side, _, volume, fl, total, price, rate, *_ = row
    key = day, code
    require((info["trade_date"], info["ts_code"]) == key and (key in calls) == available(day, code),
            "Wrong date, market or auction regime")
    shares_b = units(other[1], 1)
    alt = units(other[2], 10**6)
    free, r = [units(info[k], 10000) for k in ("free_share", "turnover_rate_f")]
    require(all(type(v) is int and v > 0 for v in (free, fl, shares_b, volume, price, total, r, rate))
            and units(other[0], 10000) == price * 100, "Unmeasured quantities or price conflict")
    args = fl, rate, free, r
    current = compare_qty(volume, *args)
    second = compare_qty(shares_b, *args)
    secondary_residual = 2 * abs(alt * fl - shares_b * 10**8)
    result = dict(day=day, symbol=code, side=side, label=label, volume_equal=volume == shares_b,
                  same_indicator_close=units(info["close"], 10**6) == price * 10000,
                  primary=current, secondary=second,
                  other_fits6=secondary_residual <= fl, other_fits4=secondary_residual <= fl * 100)
    if code[:6] in SUBJECTS and side == "case":
        result["notice"] = issue_check(day, code[:6], volume, fl, total, rate, shares_b)
    if key not in calls:
        return dict(result, status="not_applicable")
    auction_row = calls[key]
    if auction_row is None or None in auction_row.values():
        return dict(result, status="empty" if auction_row is None else "partial")
    p, q, amount = (units(auction_row[k], scale) for k, scale in (("close", 100), ("vol", 1), ("amount", 100)))
    require(auction_row["trade_date"] == day and auction_row["ts_code"] == code and
            all(type(v) is int and v >= 0 for v in (p, q, amount)) and p > 0 and (q == 0) == (amount == 0)
            and q <= min(volume, shares_b),
            "Incorrect closing activity")
    if q == 0:
        # An explicit zero pair is neither an absent row nor a positive auction print.
        return dict(result, status="reported_zero", price_match=p == price)
    return dict(result, status="measured", price_match=p == price, amount=amount_check(p, q, amount),
                call=compare_qty(q, *args), less_primary=compare_qty(volume - q, *args),
                less_secondary=compare_qty(shares_b - q, *args))


def profile(rows):
    selected = [r for r in rows if r["status"] == "measured"]
    return dict(records=len(rows), auctions=Counter(v["status"] for v in rows),
                primary=Counter(v["primary"]["state"] for v in rows),
                secondary=Counter(v["secondary"]["state"] for v in rows),
                fit4=sum(r["other_fits4"] for r in rows), fit6=sum(r["other_fits6"] for r in rows),
                prices=sum(v["price_match"] for v in selected), amounts=Counter(v["amount"]["band"] for v in selected),
                call=Counter(v["call"]["state"] for v in selected),
                subtraction=Counter(v["less_primary"]["state"] for v in selected),
                alternative=Counter(v["less_secondary"]["state"] for v in selected))


def inspect(base, *, refresh=False):
    docs = notices(base, refresh)
    pairs, days = pairing(base)
    earlier, _ = sample(pairs)
    require(all(a[:3] == b[:3] for _, _, a, b in earlier), "Check same original board")
    second, metadata = batches(base, pairs, days)
    daily, sessions = primary(base, pairs)
    require(days == sessions and pin(pair_check(daily, second, days, metadata)) == PAIRED, "Changed daily sample")
    others, stamp = collect(base)
    original = load(base / AREA / "review", WINDOWS)
    require(stamp["proof"] == FULL and pin(measure(daily, others, days, original["records"])) == INDICATORS,
            "Changed fine amounts")
    _, first = auction(base, first=True)
    calls, full = auction(base)
    require(first["proof"] == FIRST and full["proof"] == SIX, "Changed earlier calls")
    keys = {(d, c): [label, side] for d, label, a, b in earlier for c, side in ((a, "case"), (b, "peer"))}
    records = []
    for row in daily:
        key = row[0], row[2]
        if key in keys:
            require(keys[key] == [row[1], row[3]], "Unmatched daily pair")
            records.append(observation(row, second[key], others[key], calls))
    require(len(records) == len(keys) == 10 and len(calls) == 6, "Wrong dated sample")
    summary = {side: profile([v for v in records if v["side"] == side]) for side in ("case", "peer")}
    return dict(sources=[FIVE, THREE, FIRST, SIX, WINDOWS, PAIRED, FULL, INDICATORS],
                documents=docs, records=records, summary=summary, **SAFETY)


def report(base, *, save=False, refresh=False):
    packet = inspect(base, refresh=refresh)
    if save:
        require(persist(base / TARGET / "review", packet) == pin(packet), "Different earlier review")
    return dict(proof=pin(packet), checks=packet["summary"],
                notices={r["day"]: r["notice"] for r in packet["records"] if "notice" in r}, **SAFETY)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--refresh", action="store_true", help="Recheck both PDF readers against the original text")
    print(json.dumps(report(**vars(cli.parse_args(argv))), sort_keys=True))


if __name__ == "__main__":
    main()
