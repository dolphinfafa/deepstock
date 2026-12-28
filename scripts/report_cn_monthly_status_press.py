"""Distinguish actual issuer clauses from press timing for ten later treatment unknowns."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime, time, timedelta
from hashlib import sha256
import json
from pathlib import Path
import re

from deepstock.data.store import ROOT as PROJECT
from scripts.report_cn_monthly_dated_flags import BASE, PROOF as LATER, ROOT, SAFETY, indexed, load, persist, pin, require
from scripts.report_cn_risk_publication import (
    CHINA, EVIDENCE, HOME, INDEX, NAMES, PRINTED, WINDOWS, available, daily, index, key, pinned, resolve, sources,
)
from scripts.report_cn_status_evidence import evidence_tables


TABLE = PROJECT / "docs/research/cn-monthly-status-press-20261228.csv"
SOURCES = "c727b6f6d6285e53898e6bcec06a41b2b6a28bc63e025b764878fc679e48156d"
PROOF = "946d530bc5a02012fa74b7483adbb769d56da7a98a882e5982dc736d778fd89e"
CLAUSES = {
    "000936.SZ": (1, "2012\u5e74\u5143\u67085\u65e5\u8d77\u542f\u7528\u65b0\u7684\u8bc1\u5238\u7b80\u79f0\u201c\u534e\u897f\u80a1\u4efd\u201d"),
    "002150.SZ": (1, "\u539f\u8bc1\u5238\u7b80\u79f0:\u6c5f\u82cf\u901a\u6da6,\u73b0\u6539\u4e3a:\u901a\u6da6\u88c5\u5907", "\u8bc1\u5238\u7b80\u79f0(\u4e2d\u3001\u82f1\u6587)\u81ea2013\u5e749\u67086\u65e5\u8d77\u53d1\u751f\u53d8\u66f4"),
    "600699.SH": (1, "\u6ce8\u518c\u540d\u79f0\u53d8\u66f4\u7684\u8bae\u6848", "\u516c\u53f8\u540d\u79f0\u7531\u201c\u8fbd\u6e90\u5747\u80dc\u7535\u5b50\u80a1\u4efd\u6709\u9650\u516c\u53f8\u201d\u53d8\u66f4\u4e3a\u201c\u5b81\u6ce2\u5747\u80dc\u7535\u5b50\u80a1\u4efd\u6709\u9650\u516c\u53f8\u201d"),
    "000021.SZ": (2, "\u8bc1\u5238\u7b80\u79f0\u81ea2015\u5e741\u67085\u65e5\u8d77\u53d8\u66f4\u4e3a\u201c\u6df1\u79d1\u6280\u201d"),
    "600258.SH": (1, "\u8463\u4e8b\u4f1a\u73b0\u63d0\u51fa\u62df\u4fee\u6539\u516c\u53f8\u5168\u79f0\u53ca\u8bc1\u5238\u7b80\u79f0", "\u8bc1\u5238\u7b80\u79f0\u539f\u79f0:\u9996\u65c5\u9152\u5e97\u4fee\u6539\u4e3a:\u9996\u65c5\u5982\u5bb6"),
    "000811.SZ": (1, "\u8bc1\u5238\u7b80\u79f0\u81ea2017\u5e7410\u670813\u65e5\u8d77\u53d1\u751f\u53d8\u66f4,\u53d8\u66f4\u540e\u7684\u8bc1\u5238\u7b80\u79f0\u4e3a\u201c\u51b0\u8f6e\u73af\u5883\u201d"),
    "000606.SZ": (2, "\u8bc1\u5238\u7b80\u79f0\u81ea2018\u5e747\u67083\u65e5\u8d77\u7531\u201c\u795e\u5dde\u6613\u6865\u201d\u53d8\u66f4\u4e3a\u201c\u987a\u5229\u529e\u201d"),
    "000697.SZ": (2, "\u8bc1\u5238\u7b80\u79f0\u81ea2018\u5e7411\u67086\u65e5\u8d77\u7531\u201c\u70bc\u77f3\u6709\u8272\u201d\u53d8\u66f4\u4e3a\u201c\u70bc\u77f3\u822a\u7a7a\u201d"),
    "000589.SZ": (1, "\u8bc1\u5238\u7b80\u79f0\u81ea2019\u5e745\u67088\u65e5\u8d77\u7531\u201c\u9ed4\u8f6e\u80ceA\u201d\u53d8\u4e3a\u201c\u8d35\u5dde\u8f6e\u80ce\u201d"),
    "603018.SH": (2, "\u62df\u53d8\u66f4\u4e3a\u201c\u534e\u8bbe\u96c6\u56e2\u80a1\u4efd\u6709\u9650\u516c\u53f8\u201d", "\u5c1a\u9700\u83b7\u5f97\u516c\u53f8\u80a1\u4e1c\u5927\u4f1a\u5ba1\u8bae\u901a\u8fc7\u4ee5\u53ca\u5e02\u573a\u76d1\u7763\u7ba1\u7406\u90e8\u95e8\u6838\u51c6"),
}


def references(raw):
    data = raw.replace(b"\r\n", b"\n")
    require(sha256(data).hexdigest() == SOURCES, "Changed historical press assessments")
    rows = list(csv.DictReader(data.decode("ascii").splitlines()))
    require(len(rows) == 10 and {r["symbol"] for r in rows} == CLAUSES.keys(), "Different public selection")
    return indexed(rows, ("symbol", "day"))


def bounds(entry, cutoff):
    observed = date.fromisoformat(entry["day"])
    decision = date.fromisoformat(cutoff)
    require(decision < observed, "Expected subsequent status check")
    if entry["kind"] == "unresolved":
        require(not any(entry[k] for k in ("source", "published", "clock")), "Unsupported unresolved clock")
        return dict(scope="unresolved", prior_day=False, before_open=False, earlier_cutoff=False)
    require(entry["kind"] in ("article", "roundup") and entry["source"].startswith("https://") and
            re.fullmatch(r"[0-9]{2}:[0-9]{2}(?::[0-9]{2})?", entry["clock"]), "Missing press precision")
    day = date.fromisoformat(entry["published"])
    stamp = datetime.combine(day, time.fromisoformat(entry["clock"]), CHINA)
    require(day <= observed, "Later reference outside the search")
    # A roundup's heading cannot date its individual entry within the day.
    if entry["kind"] == "roundup":
        upper = datetime.combine(day+timedelta(days=1), time.min, CHINA)
        precision = "day"
    else:
        precision = "second" if len(entry["clock"]) == 8 else "minute"
        upper = stamp+(timedelta(seconds=1) if precision == "second" else timedelta(minutes=1))
    return dict(scope=precision, printed=stamp.isoformat(), upper_exclusive=upper.isoformat(),
                prior_day=day < observed, before_open=upper <= datetime.combine(observed, time(9, 30), CHINA),
                earlier_cutoff=day < decision)


def reading(symbol, pages):
    number, *words = CLAUSES[symbol]
    require(set(pages) == {"pdfium", "pypdf"}, "Two issuer readings required")
    checks = {}
    for reader, body in pages.items():
        require(number <= len(body) and symbol[:6] in body[0] and all(v in body[number-1] for v in words),
                "Different issuer, clause or page")
        checks[reader] = [[body[number-1].index(w), pin(w)] for w in words]
    return dict(page=number, anchors=checks)


def inspect(base, cache, *, raw=None):
    earlier = load(base / ROOT / "later", LATER)
    targets = [r for r in earlier["treatments"] if r["offset"] > 0 and r["ordinary"]]
    press = references(raw if raw is not None else TABLE.read_bytes())
    windows = index(base)
    require(pin(windows) == WINDOWS and len(targets) == len(press), "Original issuer window mismatch")
    positions = indexed(windows, ("symbol", "day"))
    prior = pinned(base / EVIDENCE.name / "notice-index.json", INDEX)
    folder = base / HOME.name / NAMES
    manifest = json.loads((folder / "manifests/names.json").read_bytes())["records"]
    require(pin(manifest) == PRINTED, "Different name receipt set")
    notices, _, _, _ = evidence_tables(evidence=base / EVIDENCE.name)
    result = []
    for chosen in targets:
        s, d = k = chosen["symbol"], chosen["day"]
        record, source, media = positions[k], notices[k], press.pop(k)
        details = daily(record, prior[key(s, d)])
        require(details["clock"] == chosen["directory"] and details["state"] == chosen["state"] == "stable"
                and details["controls"] == chosen["controls"] == ["normal"]*3 and
                details["status"] == source["assessment"] == chosen["assessment"] and
                details["duplicates"] == chosen["common"] and not chosen["opening_proven"], "Changed issuer control")
        path = record["selection"]["on"]["path"]
        file, version = resolve(path, [*sources(base), folder])
        require(version == manifest[path] == source["document_sha256"] and source["source"].endswith("/"+path),
                "Wrong retained issuer version")
        texts, proof = available(file, version, cache)
        require(proof["complete"], "Incomplete PDF")
        parsed = reading(s, texts)
        require(str(parsed["page"]) == source["pages"], "Changed physical page")
        dates = {side: row["day"] if row else None for side, row in record["selection"].items()}
        require((not dates["before"] or dates["before"] < d) and dates["on"] == d and
                (not dates["after"] or d < dates["after"]), "Inverted notice window")
        result.append(dict(symbol=s, day=d, cutoff=chosen["cutoff"], offset=chosen["offset"],
                           sources=[pin(chosen), pin(record), pin(source), pin(media), pin(proof)],
                           assessment=details["status"], near_midnight=chosen["near_midnight"], dates=dates,
                           clauses=parsed, public=bounds(media, chosen["cutoff"]), delivery_verified=False))
    require(not press, "Missing later treatment review")
    return dict(host="server", inputs=[LATER, SOURCES, WINDOWS, INDEX, PRINTED], records=result, **SAFETY)


def counts(rows):
    return dict(dates=len(rows), types=Counter(r["assessment"] for r in rows),
                scope=Counter(r["public"]["scope"] for r in rows), midnight=sum(r["near_midnight"] for r in rows),
                adjacent={k: sum(bool(r["dates"][k]) for r in rows) for k in ("before", "after")},
                **{k: sum(r["public"][k] for r in rows) for k in ("prior_day", "before_open", "earlier_cutoff")})


def report(base=BASE, *, cache, save=False):
    doc = inspect(base, cache)
    require(pin(doc) == PROOF, "Changed publication or time evidence")
    if save:
        persist(base / ROOT / "press", doc)
    return dict(proof=PROOF, counts=counts(doc["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
