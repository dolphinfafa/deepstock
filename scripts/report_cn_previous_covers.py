"""Check whether the retained covers establish a day in the one-day C1 discrepancies."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from scripts.report_cn_later_releases import read_original, stores
from scripts.report_cn_other_controls import DEFAULT, FOLDER, READINGS, SAFETY, load, persist, pin, require, roster
from scripts.report_cn_other_leads import compact

CHECK = {
    "1207704387": ("server", "000587", "20191231", "\u91d1\u6d32\u6148\u822a\u96c6\u56e2\u80a1\u4efd\u6709\u9650\u516c\u53f8", "2019\u5e74\u5e74\u5ea6\u62a5\u544a", "04"),
    "1207704383": ("server", "000587", "20200331", "\u91d1\u6d32\u6148\u822a\u96c6\u56e2\u80a1\u4efd\u6709\u9650\u516c\u53f8", "2020\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u5168\u6587", "04"),
    "1208355663": ("quantitative", "002291", "20200630", "\u661f\u671f\u516d\u80a1\u4efd\u6709\u9650\u516c\u53f8", "2020\u5e74\u534a\u5e74\u5ea6\u62a5\u544a", "08"),
    "1208626650": ("quantitative", "002291", "20200630", "\u661f\u671f\u516d\u80a1\u4efd\u6709\u9650\u516c\u53f8", "2020\u5e74\u534a\u5e74\u5ea6\u62a5\u544a(\u66f4\u65b0\u540e)", "08"),
}


def cover(page, issuer, period, month):
    text = compact(page)
    require(issuer in text and period in text and text.endswith("2020\u5e74" + month + "\u6708")
            and not re.search(r"2020\u5e74\d+\u6708\d+\u65e5", text), "Different cover or explicit day")
    return "2020" + month


def report(base, host, *, save=False):
    old = load(base / FOLDER / "readings", READINGS[host])
    q = roster(base, host)
    roots = stores(base)
    results = {}
    for path, row in q.items():
        key = Path(path).stem
        if key not in CHECK:
            continue
        source, code, period, issuer, duration, month = CHECK[key]
        v = old["results"][path]
        require(source == host and row[:2] == [code, period] and row[3] == v["source"]
                and v["complete"] and v["table"]["status"] == "verified", "Wrong report")
        data, proof = read_original(base, roots, path, row[3])
        require(v["text"] == proof, "Changed source")
        a, b = [cover(data["pages"][r][0], issuer, duration, month) for r in ("pdfium", "pypdf")]
        require(a == b, "Different cover dates")
        results[path] = dict(receipt=pin(v), source=row[3], month=a, day=None, update="\u66f4\u65b0\u540e" in duration,
                             layout=pin([compact(data["pages"][r][0]) for r in ("pdfium", "pypdf")]))
    require({Path(k).stem for k in results} == {k for k, v in CHECK.items() if v[0] == host}, "Incomplete covers")
    packet = dict(host=host, input=READINGS[host], records=results, **SAFETY)
    if save:
        persist(base / FOLDER / "covers", packet)
    return dict(host=host, proof=pin(packet), documents=len(results), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=sorted(READINGS))
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
