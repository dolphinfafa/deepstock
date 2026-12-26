"""Reproduce the specific dated clauses in 139 issuer notices on the collecting computer."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date
import gzip
import json
from pathlib import Path
import re

from deepstock.data.store import ROOT
from deepstock.research.provenance import text_sha256
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_listing_directory import EVENT, intervals, schedule
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_listing_readings import AREA, archive, available, paper
from scripts.report_cn_statement_evidence import URL, require

TABLE = ROOT / "docs/research/cn-listing-dates-20261227.csv"
TABLE_SHA = "9c6af742edd9250091d43a8d6489d8f58b6b7d55a87efce31d2224a7382047fd"
PAGES = "b68087184a3a10a12797ec465c559c306774cce30ccf611fb4eb3d7c1b568f90"
LOG = "6805c3d9445b28fd836a1bc072620e3c9be3977ffebe4bc2a24bba4f076167d8"
FAILURE = "2326941409545086b97b307f30e5dccd3d02b239d078757836f32e8f859151fa"
WEB = "b6cdf0a642f37f17985402ac5c4b6758e4c293db4bab465ffe87c38d3f725d58"

# These expressions reproduce a human-reviewed heading or clause on a particular
# physical page. They cannot promote a new source, a forecast or a risk warning.
DATE = r"(?P<day>20\d\d\u5e74\d{1,2}\u6708\d{1,2}\u65e5)"
TERMS = {
    "start_label": ("start", r"\u6682\u505c\u4e0a\u5e02\u8d77\u59cb\u65e5:" + DATE),
    "suspension_order": ("start", r"\u516c\u53f8\u80a1\u7968\u5c06?\u81ea" + DATE + r"\u8d77\u6682\u505c\u4e0a\u5e02"),
    "history": ("start", r"(?:\u5df2|\u516c\u53f8\u80a1\u7968)\u4e8e" + DATE + r"\u88ab\u6df1\u5733\u8bc1\u5238\u4ea4\u6613\u6240(?:\u5b9e\u65bd)?\u6682\u505c\u4e0a\u5e02"),
    "effective_return": ("resumption",
                         r"(?:\u80a1\u7968(?:\u83b7\u51c6\u4e8e|\u81ea|\u5c06\u4e8e)|3\u3001\u81ea)" + DATE
                         + r"\u8d77?(?:\u516c\u53f8\u80a1\u7968|\u5728(?:\u6df1\u5733|\u4e0a\u6d77)\u8bc1\u5238\u4ea4\u6613\u6240(?:\(\u4ee5\u4e0b\u7b80\u79f0\u201c\u4e0a\u4ea4\u6240\u201d\))?)?\u6062\u590d\u4e0a\u5e02"),
    "first_day": ("resumption", r"\u6062\u590d\u4e0a\u5e02\u540e?\u7684(?:\u9996|\u7b2c\u4e00)\u4e2a\u4ea4\u6613\u65e5[\u4e3a(]?" + DATE),
    "exit_trading": ("delisting_trading",
                     r"\u516c\u53f8\u80a1\u7968\u8fdb\u5165\u9000\u5e02\u6574\u7406\u671f\u7684\u8d77\u59cb\u65e5:" + DATE
                     + r"|(?:\u516c\u53f8\u80a1\u7968(?:\u81ea|\u5c06\u4e8e)|\u4e0b\u4e00\u4e2a\u4ea4\u6613\u65e5\()" + DATE.replace("<day>", "<start>")
                     + r"(?:\)\u8d77,\u516c\u53f8\u80a1\u7968|\u8d77)?\u8fdb\u5165\u9000\u5e02\u6574\u7406\u671f"),
    "removal_date": ("delisting", r"\u6458\u724c\u65e5\u671f[:\u4e3a]" + DATE),
}
EXPRESSIONS = {k: re.compile(pattern) for k, (_, pattern) in TERMS.items()}


def dates(text, name):
    out = {}
    for match in EXPRESSIONS[name].finditer(text):
        value = match["day"] or match["start"]
        y, m, d = map(int, re.findall(r"\d+", value))
        day = date(y, m, d).strftime("%Y%m%d")
        out.setdefault(day, set()).add(pin(match[0]))
    return out


def clause(row, reads):
    """The same normalized clause must survive both extractions, including the full effective day."""
    name, day = row["clause"], row["effective"]
    require(name in TERMS and TERMS[name][0] == row["event"] and set(reads) == {"pdfium", "pypdf"},
            "Wrong action or absent reader")
    values = [dates(reads[lib], name) for lib in ("pdfium", "pypdf")]
    require(all(set(r) == {day} for r in values), "Missing or ambiguous effective date")
    common = values[0][day] & values[1][day]
    require(common, "Different wording on the selected page")
    return sorted(common)


def validate(rows, keys):
    expected = {}
    windows = schedule(keys)
    for i, (code, start, end, outcome) in enumerate(keys):
        expected[code, start, "start"] = i, start
        if outcome != "coverage_limit":
            expected[code, start, outcome] = i, end
    out = {}
    for row in rows:
        key = row["symbol"], row["spell_start"], row["event"]
        name, pub, page = row["clause"], row["publication"], row["page"]
        require(key in expected and name in TERMS and TERMS[name][0] == key[2], "Unexpected or repeated event")
        i, day = expected.pop(key)
        source = row["source"]
        path = source.removeprefix(URL)
        match = EVENT.fullmatch(path)
        require(match and source.startswith(URL) and path not in out and match[1].replace("-", "") == pub
                and row["effective"] == day and re.fullmatch("[1-9][0-9]*", page), "Changed original or date")
        side = "warm" if name == "history" else "start" if key[2] == "start" else "stop"
        require((i, side) in windows, "Missing discovery window")
        symbol, first, last = windows[i, side]
        require(first <= pub <= last and symbol == key[0][:6], "Out-of-window publication")
        out[path] = dict(row, index=i, window=str(i) + "/" + side)
    require(not expected, "Missing events")
    return out


def choices():
    require(text_sha256(TABLE) == TABLE_SHA, "Unreviewed dated clauses")
    with TABLE.open(encoding="ascii", newline="") as stream:
        rows = list(csv.DictReader(stream))
    require(len(rows) == 139, "Different boundary count")
    return validate(rows, intervals())


def discontinued(root):
    from scripts.capture_cn_listing_notices import descriptions, receipt
    web = descriptions(root, "html")
    failed = json.loads((root / "refused.json").read_bytes())
    require(failed["status"] == 404 and pin(failed) == FAILURE, "Different old web inventory")
    copies = {}
    for path, fields in sorted(web.items(), reverse=True):
        if path == failed["path"]:
            break
        _, copies[path] = receipt(root, path, fields, "html")
    require(len(copies) == 3 and pin(copies) == WEB, "Changed static notices")
    return dict(verified=len(copies), unavailable=1, unrequested=len(web) - len(copies) - 1,
                copies=WEB, failure=FAILURE)


def review(file, version, code, pub, prior, cache, keys, windows, row):
    pages, proof = available(file, version, cache)
    terms = paper(code, pub, pages, keys, windows)
    require(prior == dict(code=code, day=pub, proof=proof, mentions=terms), "Changed original reading")
    results = []
    for key, claim in terms.items():
        kind = key.split("/")[1]
        for name, (event, _) in TERMS.items():
            if event != kind:
                continue
            for reader, bodies in pages.items():
                for i, text in enumerate(bodies, 1):
                    for value in sorted(dates(text, name)):
                        if value != claim["effective"]:
                            results.append([key, name, reader, i, value])
    if row is None:
        return results, None
    key, pg = str(row["index"]) + "/" + row["event"], int(row["page"])
    shared = terms[key]["common"]
    require(proof["complete"] and row["publication"] == pub and row["symbol"][:6] == code
            and terms[key]["effective"] == row["effective"] and shared["code"] and pg in shared["near"],
            "Missing issuer code or common dated page")
    phrases = clause(row, {lib: texts[pg-1] for lib, texts in pages.items()})
    return results, dict(digest=version, texts=proof["texts"], page=pg, wording=phrases, code=shared["code"])


RELATED = {
    # Earlier, cancelled and revised texts here can only corroborate another announcement.
    "finalpage/2017-12-09/1204206641.PDF": (2, "resumption", 1, "first_day"),
    "finalpage/2017-12-13/1204216975.PDF": (2, "resumption", 1, "first_day"),
    "finalpage/2017-12-13/1204216974.PDF": (2, "resumption", 2, "first_day"),
    "finalpage/2012-10-12/61646431.PDF": (3, "resumption", 2, "effective_return"),
    "finalpage/2010-01-05/57467212.PDF": (22, "start", 1, "history"),
}
CONFLICT = "finalpage/2007-05-11/23353754.PDF"
ALTERNATE = {CONFLICT: [["22/start", "start_label", lib, 1, "20060511"] for lib in ("pdfium", "pypdf")]}


def related(keys):
    out = {}
    for path, (i, event, page, name) in RELATED.items():
        code, start, stop, kind = keys[i]
        require(event in ("start", kind), "Wrong related announcement")
        out[path] = dict(symbol=code, index=i, event=event, clause=name, publication=path[10:20].replace("-", ""),
                         effective=start if event == "start" else stop, page=str(page))
    return out


def report(base, cache, save=False):
    root = base / AREA
    checked = discontinued(root)
    selected = choices()
    keys = intervals()
    windows = schedule(keys)
    descriptions, originals, ledger = archive(base, "quantitative")
    data = json.loads(gzip.decompress((root / "readings" / (PAGES + ".json.gz")).read_bytes()))
    require(pin(data) == PAGES and data["receipts"] == ledger == LOG and data["input"] == pin(descriptions)
            and selected.keys() <= originals.keys() == data["records"].keys(), "Changed public evidence")
    extra = related(keys)
    require(not extra.keys() & selected.keys(), "A context notice was selected")
    confirmations, flags, controls = {}, {}, {}
    for path, (file, version) in sorted(originals.items()):
        code, day, _ = descriptions[path]
        different, chosen = review(file, version, code, day, data["records"][path], cache, keys, windows,
                                   selected.get(path) or extra.get(path))
        if chosen:
            if path in extra:
                controls[path] = chosen
            else:
                confirmations[path] = chosen
        if different:
            flags[path] = different
    require(confirmations.keys() == selected.keys(), "Incomplete clause checks")
    require(flags == ALTERNATE and controls.keys() == extra.keys(), "Changed conflict or cross-check")
    packet = dict(controls=controls, ledger=LOG, table=TABLE_SHA, observations=PAGES, records=confirmations, other_dates=flags,
                  html=checked, holdout_locked=True, returns_examined=False, strategy_input_approved=False)
    if save:
        persist(root / "clauses", packet)
    return dict(proof=pin(packet), total=len(confirmations), actions=Counter(r["event"] for r in selected.values()),
                clauses=Counter(r["clause"] for r in selected.values()), other_dates=len(flags), html=checked,
                holdout_locked=True, returns_examined=False, strategy_input_approved=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.cache, args.save), sort_keys=True))
