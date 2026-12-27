"""Read fixed, same-day C1 correction and listing leads on the original hosts without provider amounts."""
from __future__ import annotations

import argparse
from collections import Counter
from itertools import accumulate
import json
from pathlib import Path
import re
import unicodedata

from scripts.cn_other_directory import LEADS, ROOT
from scripts.cn_prior_text import VERSIONS, cached
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_other_readings import (
    ACQUIRED, CONFIRMED, DEFAULT, FOLDER, PUBLIC, SAFETY, SECURITY, load, persist, pin, require, resolve, stores,
)

NUMBER = re.compile(r"[+-]?(?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]*|0)\.[0-9]{2}")
HOSTS = ("server", "quantitative")
ANNUAL = "finalpage/2018-04-12/1204616257.PDF"
EXTRA = ("listing", "texts", "comparative", "annual", "advanced", "lead-amounts")
DAYS = ("0331", "0630", "0930")


def plain(value):
    return unicodedata.normalize("NFKC", value).replace("\u2212", "-").replace("\u2014", "-").replace("\u2013", "-")


def compact(value):
    return "".join(plain(value).split())


def numeric(value):
    require(NUMBER.fullmatch(value), "Nonmonetary or detached sign")
    return int(value.replace(",", "").replace(".", ""))


def verify_three(values, sequence):
    require(len(values) == 3 and sequence in ("before_after_delta", "before_delta_after"),
            "Unverified correction column layout")
    old, revised, delta = values if sequence == "before_after_delta" else [values[0], values[2], values[1]]
    require(revised == old + delta, "Unbalanced correction")
    return dict(value=amount(revised), original=amount(old), change=amount(delta), layout=sequence)


def read_row(page, caption, count, *, percentage=False):
    """Find a complete ownership caption even when split across adjacent lines. Preserve number separators."""
    cells = [plain(s).strip() for s in page.splitlines() if s.strip()]
    found = []
    for end, line in enumerate(cells):
        hit = NUMBER.search(line)
        if not hit:
            continue
        if not any(compact("".join(cells[beg:end]) + line[:hit.start()]) == caption
                   for beg in range(max(0, end-4), end+1)):
            continue
        parts = line[hit.start():].split()
        if percentage:
            require(parts and re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?%", parts[-1]), "Missing percentage")
            parts.pop()
        require(len(parts) == count, "Wrong column count")
        found.append([numeric(s) for s in parts])
    require(len(found) == 1, "Missing or ambiguous ownership row")
    return found[0]


def period_head(text, markers):
    offset = 0
    for s in markers:
        point = text.find(s, offset)
        require(point >= offset, "Missing or reordered duration, unit or ownership")
        offset = point + len(s)


def quarterly(pages):
    quarter, yearly = pages[7], pages[71]
    require("600677" in compact(pages[0]), "Missing annual publisher")
    period_head(compact(quarter), [
        "2017\u5e74\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6570\u636e", "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01", "\u7b2c\u4e00\u5b63\u5ea6(1-3\u6708\u4efd)", "\u7b2c\u4e8c\u5b63\u5ea6(4-6\u6708\u4efd)",
        "\u7b2c\u4e09\u5b63\u5ea6(7-9\u6708\u4efd)", "\u7b2c\u56db\u5b63\u5ea6(10-12\u6708\u4efd)", "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6",
    ])
    period_head(compact(yearly), ["\u5408\u5e76\u5229\u6da6\u8868", "2017\u5e741-12\u6708", "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01", "\u672c\u671f\u53d1\u751f\u989d\u4e0a\u671f\u53d1\u751f\u989d",
                                  "\u6309\u6240\u6709\u6743\u5f52\u5c5e\u5206\u7c7b", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"])
    quarters = read_row(quarter, "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6", 4)
    full, prior = read_row(yearly, "2.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6", 2)
    require(sum(quarters) == full, "Annual and discrete quarterly totals disagree")
    return {"2017" + suffix: dict(value=amount(value), layout="quarter_sum", annual=amount(full), pages=[8, 72])
            for suffix, value in zip(DAYS, list(accumulate(quarters))[:3], strict=True)}


def adjusted(pages):
    out = {}
    for suffix, a, b, months in zip(DAYS, [4, 9, 17], [4, 10, 18], [3, 6, 9], strict=True):
        section = "".join(pages[a-1:b])
        period_head(compact(section), [
            "\u5408\u5e76\u5229\u6da6\u8868", f"2017\u5e741-{months}\u6708", "\u7f16\u5236\u5355\u4f4d:\u4e1c\u65b9\u65f6\u4ee3\u7f51\u7edc\u4f20\u5a92\u80a1\u4efd\u6709\u9650\u516c\u53f8",
            "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01", "\u9879\u76ee\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6",
        ])
        values = read_row(pages[b-1], "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6", 2)
        out["2017"+suffix] = dict(value=amount(values[0]), comparison=amount(values[1]),
                                   layout="current_prior", pages=sorted({a, b}))
    return out


def corrected(pages):
    out = {}
    for p, n, months in zip(DAYS, (4, 5, 6), (3, 6, 9), strict=True):
        page = pages[n-1]
        period_head(compact(page), [f"\u5bf92017\u5e741\u81f3{months}\u6708\u5408\u5e76\u5229\u6da6\u8868\u9879\u76ee\u7684\u5f71\u54cd", "\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143", "\u66f4\u6b63\u524d\u6570",
                                    "\u66f4\u6b63\u6570", "\u8c03\u6574\u540e\u6570" if n == 5 else "\u66f4\u6b63\u540e\u6570", "\u5408\u5e76\u6570\u5408\u5e76\u6570\u5408\u5e76\u6570",
                                    "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"])
        values = read_row(page, "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6", 3)
        out["2017"+p] = dict(**verify_three(values, "before_delta_after"), pages=[n])
    return out


def september(pages):
    anchor = "\u5bf92010\u5e741-9\u6708\u4efd\u5229\u6da6\u8868\u90e8\u5206\u4f1a\u8ba1\u6570\u636e\u7684\u66f4\u6b63"
    page = pages[2]
    period_head(compact(page), [anchor, "\u91d1\u989d\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143", "\u9879\u76ee\u66f4\u6b63\u524d\u66f4\u6b63\u540e\u53d8\u52a8\u503c", "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"])
    rows = page.splitlines()
    matches = [i for i, line in enumerate(rows) if anchor in compact(line)]
    require(len(matches) == 1, "Missing or repeated nine-month heading")
    values = read_row("\n".join(rows[matches[0]:]), "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6", 3)
    return {"20100930": dict(**verify_three(values, "before_after_delta"), pages=[3])}


def half_year(pages):
    text = compact(pages[0])
    period_head(text, ["2015\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u6458\u8981", "\u4e3b\u8981\u8d22\u52a1\u6570\u636e", "\u672c\u62a5\u544a\u671f\u4e0a\u5e74\u540c\u671f", "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6(\u5143)"])
    values = read_row(pages[0], "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6(\u5143)", 2, percentage=True)
    return {"20150630": dict(value=amount(values[0]), comparison=amount(values[1]), layout="summary", pages=[1])}


def listing(pages):
    period_head(compact(pages[0]), ["\u4e0a\u6d77\u5eb7\u8fbe\u5316\u5de5\u65b0\u6750\u6599\u80a1\u4efd\u6709\u9650\u516c\u53f8", "\u9996\u6b21\u516c\u5f00\u53d1\u884c\u80a1\u7968\u4e0a\u5e02\u516c\u544a\u4e66"])
    period_head(compact(pages[12]), ["2012\u5e741-3\u6708", "2011\u5e741-3\u6708", "\u5f52\u5c5e\u4e8e\u53d1\u884c\u4eba\u80a1\u4e1c\u7684\u51c0\u5229\u6da6(\u5143)"])
    values = read_row(pages[12], "\u5f52\u5c5e\u4e8e\u53d1\u884c\u4eba\u80a1\u4e1c\u7684\u51c0\u5229\u6da6(\u5143)", 2, percentage=True)
    repeats = re.findall(r"\u5f52\u5c5e\u4e8e\u53d1\u884c\u4eba\u80a1\u4e1c\u7684\u51c0\u5229\u6da6\u4e3a([0-9.,+-]+)\u5143", compact(pages[13]))
    require(len(repeats) == 1 and numeric(repeats[0]) == values[0], "Listing narrative differs")
    return {"20120331": dict(value=amount(values[0]), comparison=amount(values[1]), layout="listing", pages=[13, 14])}


def rounded(pages):
    period_head(compact(pages[0]), ["\u6000\u96c6\u767b\u4e91\u6c7d\u914d\u80a1\u4efd\u6709\u9650\u516c\u53f8", "\u9996\u6b21\u516c\u5f00\u53d1\u884c\u80a1\u7968\u62db\u80a1\u610f\u5411\u4e66"])
    period_head(compact(pages[388]), ["\u516c\u53f82013\u5e741\u81f39\u6708\u4e3b\u8981\u8d22\u52a1\u4fe1\u606f", "\u5355\u4f4d:\u4e07\u5143", "\u9879\u76ee2013\u5e741\u81f39\u6708",
                                      "2013\u5e747-9\u6708", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"])
    values = read_row(pages[388], "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6", 4)
    # A number rounded to 0.01 ten-thousand yuan identifies a 100 yuan increment only.
    return {"20130930": dict(display=amount(values[0] * 10000), step_fen=10000, layout="rounded", pages=[389])}


METHODS = {
    "58765553": september, "1201491130": half_year, "1205131089": adjusted, "1204792299": corrected,
    "60824100": listing, "63464581": rounded, "63465610": rounded, "1204616257": quarterly,
}

EXCLUDED = {
    "58765554": "estimate",
    "1204616249": "image_with_corrupt_text",
    "1204616250": "notes",
    "1204616251": "image_with_corrupt_text",
    "1204616253": "scan",
    "1204616254": "no_separate_attribution",
}


def assignments(base, host):
    if host == "server":
        meta = load(base / ROOT / "confirmed", CONFIRMED)
        held = meta["held"]
        roles = {path: [*v[:3], held[path][0]] for path, v in meta["leads"].items() if path in held}
        require(meta["reports"][ANNUAL][:3] == ["600677", "20171231", "20180412"]
                and all(held[k][2] == [host] for k in [*roles, ANNUAL]), "Missing server originals")
        roles[ANNUAL] = ["600677", "annual", "20180412", held[ANNUAL][0]]
    else:
        require(host == "quantitative", "Unknown reader")
        folder = base / FOLDER
        papers = json.loads((folder / "manifest.json").read_bytes())
        receipts = load(folder / "receipts", ACQUIRED)
        require(pin(papers) == receipts["request"] == PUBLIC and receipts["host"] == host,
                "Wrong collection or request")
        roles = {path: [*v[:3], receipts["versions"][path][0]] for path, v in papers["files"].items()
                 if not v[1].isdigit()}
    require(len(roles) == (4 if host == "server" else 10), "Incomplete lead assignment")
    return roles


def inspect(data, path, code, role, day):
    ident = SECURITY.fullmatch(path)
    require(ident and path[10:20].replace("-", "") == day and (
        (path == ANNUAL and (code, role, day) == ("600677", "annual", "20180412"))
        or LEADS.get(ident[2]) == (code, day, role)), "Unidentified source")
    readers = data["pages"]
    require(set(readers) == {"pdfium", "pypdf"} and data["readers"] == VERSIONS
            and set(data["issues"]) == set(readers) and not any(data["issues"].values())
            and len(readers["pdfium"]) == len(readers["pypdf"]) > 0, "Incomplete or unpinned document")
    key = ident[2]
    pages = len(readers["pdfium"])
    if key in EXCLUDED:
        return dict(status=EXCLUDED[key], terms={}, pages=pages)
    require(key in METHODS, "No approved lead reader")
    if code not in ("002669", "002715"):
        require(all(code in compact(p[0]) for p in readers.values()), "Issuer missing from cover")
    primary = METHODS[key](readers["pdfium"])
    other = METHODS[key](readers["pypdf"])
    require(primary == other and all(p < day for p in primary), "Different lead evidence or dates")
    status = "rounded" if code == "002715" else "annual_sum" if path == ANNUAL else "direct"
    return dict(status=status, terms=primary, pages=pages)


def report(base, host, *, save=False, refresh=False):
    roles = assignments(base, host)
    area = base.parent / "takeover-20261224" / "filing-readers30"
    paths = stores(base)
    results = {}
    for path, (code, role, day, sha) in sorted(roles.items()):
        receipt = resolve(path, paths)
        require(receipt and receipt[1] == sha, "Missing original or different bytes")
        cache = next((area / k for k in EXTRA if (area / k / (sha + ".json.gz")).is_file()), area / "leads55")
        data, tag = cached(receipt[0], sha, cache, refresh=refresh)
        value = inspect(data, path, code, role, day)
        results[path] = dict(code=code, role=role, publication=day, source=sha, text=tag, **value)
    packet = dict(assignment=pin(roles), host=host, request=CONFIRMED, versions=VERSIONS, results=results, **SAFETY)
    if save:
        persist(base / FOLDER / "leads", packet)
    return dict(proof=pin(packet), files=len(roles), status=Counter(v["status"] for v in results.values()),
                positions=sum(len(v["terms"]) for v in results.values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=HOSTS)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
