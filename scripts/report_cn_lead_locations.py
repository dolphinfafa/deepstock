"""Look for independent page leads in the fixed 228 attachments. No accounting or availability inference."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import json
from pathlib import Path
import re

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_leads import (
    AREAS, DEFAULT, FOLDER_NAME, OLD, ROOT, check, ledger, site,
)
from scripts.cn_comparative_gaps import LOCKS, load, pin, require
from scripts.cn_prior_text import VERSIONS, cached
from scripts.cn_public_reports import resolve
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_lead_long import ENGINES, LONG, SOURCE, supplement


EVIDENCE = "lead-locations"
REFERENCES = dict(OLD, additional=SOURCE)
SIGNALS = {
    "change": r"\u8c03\u6574|\u5dee\u9519|\u66f4\u6b63|\u53d8\u66f4|\u4fee\u6b63|\u91cd\u8ff0|\u4fee\u8ba2|\u8ffd\u6eaf|\u8865\u5145\u62ab\u9732|\u91cd\u65b0\u62ab\u9732",
    "strong": r"\u5dee\u9519\u66f4\u6b63|\u66f4\u6b63\u516c\u544a|\u8ffd\u6eaf\u91cd\u8ff0|\u524d\u671f\u5dee\u9519|\u4f1a\u8ba1\u5dee\u9519|\u66f4\u6b63\u7248|\u91cd\u65b0\u62ab\u9732|\u91cd\u5927\u8c03\u6574|\u6570\u636e\u8c03\u6574",
    "earlier": r"(?:\u53d8\u66f4|\u4fee\u6b63|\u8c03\u6574|\u66f4\u6b63|\u91cd\u8ff0|\u4fee\u8ba2|\u5dee\u9519\u66f4\u6b63|\u8ffd\u6eaf)\u524d|\u539f\u62ab\u9732|\u539f\u62a5\u544a",
    "later": r"(?:\u53d8\u66f4|\u4fee\u6b63|\u8c03\u6574|\u66f4\u6b63|\u91cd\u8ff0|\u4fee\u8ba2|\u5dee\u9519\u66f4\u6b63|\u8ffd\u6eaf)\u540e|\u7ecf\u8c03\u6574",
    "audit": r"\u5ba1\u8ba1\u62a5\u544a|\u5ba1\u8ba1\u610f\u89c1|\u5df2\u7ecf\u5ba1\u8ba1|\u7ecf\u5ba1\u8ba1\u7684|\u7ecf.{1,16}\u4f1a\u8ba1\u5e08\u4e8b\u52a1\u6240\u5ba1\u8ba1",
    "unaudited": r"\u672a\u7ecf\u5ba1\u8ba1|\u5c1a\u672a\u5ba1\u8ba1|\u672a\u5ba1\u8ba1|\u6ca1\u6709\u7ecf\u8fc7\u5ba1\u8ba1",
    "scope": r"\u5408\u5e76(?:\u53ca\u516c\u53f8)?\u5229\u6da6\u8868|\u5408\u5e76\u8d22\u52a1\u62a5\u8868",
    "standalone": r"\u6bcd\u516c\u53f8\u5229\u6da6\u8868|\u516c\u53f8\u4e2a\u522b\u62a5\u8868|\u6bcd\u516c\u53f8\u8d22\u52a1\u62a5\u8868",
    "other": r"\u975e\u7ecf\u5e38\u6027\u635f\u76ca|\u6263\u9664\u975e\u7ecf\u5e38|\u5c11\u6570\u80a1\u4e1c\u635f\u76ca|\u80a1\u4efd\u652f\u4ed8",
    "audit_columns": r"\u5ba1\u8ba1\u62a5\u544a\u6570\u636e.{0,25}\u534a\u5e74\u5ea6\u62a5\u544a\u6570\u636e",
}
RULES = {k: re.compile(expr) for k, expr in SIGNALS.items()}
PARENT = re.compile(r"\u5f52\u5c5e(?:\u4e8e)?(?:(?:\u4e0a\u5e02|\u6bcd|\u672c)?\u516c\u53f8(?:\u666e\u901a\u80a1)?(?:\u6240\u6709\u8005|\u80a1\u4e1c)|\u6bcd\u516c\u53f8|\u6bcd\u4f01\u4e1a)"
                    r"(?:\u7684|\u4eab\u6709\u7684)?(?:\u51c0\u5229\u6da6|\u51c0\u4e8f\u635f|\u51c0\u635f\u76ca)|\u5f52\u6bcd\u51c0\u5229\u6da6")
NUMBER = re.compile(r"(?<![\d.,(+-])([+-]?)([1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]{3,})\.(\d\d)(?![\d%])")
PAIR = re.compile(r"((?:[+-]?[1-9][0-9]{0,2}(?:,[0-9]{3})+\.[0-9]{2}){2,})(?![\d%])")
SMALL = re.compile(r"[+-]?[1-9][0-9]{0,2}(?:,[0-9]{3})+\.[0-9]{2}")
SEASONS = {"0331": r"(?:\u7b2c?[\u4e001]\u5b63(?:\u5ea6|\u62a5)|\u9996\u5b63)", "0630": r"(?:\u534a\u5e74\u5ea6?|\u4e2d\u671f|\u4e2d\u62a5|\u4e0a\u534a\u5e74)",
           "0930": r"(?:\u7b2c?[\u4e093]\u5b63(?:\u5ea6|\u62a5)|\u524d[\u4e093]\u5b63|[\u4e001][-~\u81f3][\u4e093]\u5b63)", "1231": r"(?:\u5e74\u5ea6|\u5e74\u62a5)"}


@lru_cache(maxsize=64)
def period_rule(period):
    y, m, d = period[:4], str(int(period[4:6])), period[6:]
    require(re.fullmatch(r"20[12]\d", y) and period[4:] in SEASONS, "Wrong fiscal date")
    calendar = rf"{y}(?:\u5e740?{m}\u6708{d}\u65e5?|[./-]0?{m}[./-]{d})|(?<!\d){period}(?!\d)"
    term = SEASONS[period[4:]]
    span = rf"{y}\u5e74(?:0?1\u6708?(?:1\u65e5)?[-~\u81f3]{y}\u5e740?{m}\u6708|0?1\u6708?(?:1\u65e5)?[-~\u81f3]0?{m}\u6708|{term})"
    if period.endswith("1231"):
        span = rf"{span}|{y}\u5e74\u5ea6|{y}\u5e74\u62a5"
    return re.compile(calendar), re.compile(span)


def following(body, start):
    """Only nearby, full-precision locators. E.g. two adjacent grouped tokens can be merged by normalization."""
    fragment = body[start:start + 99]
    stop = re.search("\u6263\u9664|\u5c11\u6570\u80a1\u4e1c|\u8425\u4e1a\u6536\u5165|\u5f52\u5c5e\u4e8e|\u57fa\u672c\u6bcf\u80a1|\u73b0\u91d1\u6d41\u91cf|\u5176\u4ed6\u7efc\u5408", fragment)
    if stop:
        fragment = fragment[:stop.start()]
    pairs = [m.span() for m in PAIR.finditer(fragment) if not m.start() or fragment[m.start()-1] not in "(+-0123456789,."]
    offsets = [(m.start(), m[0]) for m in NUMBER.finditer(fragment)
               if not any(a <= m.start() < b for a, b in pairs)]
    for a, b in pairs:
        offsets.extend((a + m.start(), m[0]) for m in SMALL.finditer(fragment[a:b]))
    return [[start + i, pin(s)] for i, s in sorted(offsets)]


def locate(pages, periods):
    hits, dates, owner, empty = defaultdict(list), {t: defaultdict(list) for t in periods}, [], []
    for n, raw in enumerate(pages, 1):
        text = norm(raw).replace("\u2014", "-").replace("\u2013", "-").replace("\u2212", "-")
        if not text:
            empty.append(n)
            continue
        for k, rule in RULES.items():
            if rule.search(text):
                hits[k].append(n)
        for term, found in dates.items():
            exact, phrase = period_rule(term)
            if exact.search(text):
                found["date"].append(n)
            if phrase.search(text):
                found["heading"].append(n)
        for match in PARENT.finditer(text):
            owner.append([n, match.start(), following(text, match.end())])
    return dict(terms=dict(hits), fiscal={t: dict(v) for t, v in dates.items()}, owner=owner, blank=empty,
                pages=len(pages))


def common(a, b):
    return sorted(set(a) & set(b))


def compare(a, b, term):
    """Shared-page leads only. A same-page flag does not establish a table, column, period or signature."""
    def local(r):
        when = r["fiscal"][term]
        found = {**r["terms"], **when}
        found["period"] = sorted(set(when.get("date", []) + when.get("heading", [])))
        found["owner"] = [n for n, i, values in r["owner"]]
        found["numbers"] = [n for n, i, values in r["owner"] if values]
        found["two"] = [n for n, i, values in r["owner"] if len(values) >= 2]
        return found

    x, y = local(a), local(b)
    keys = set(x) | set(y)
    both = {k: common(x.get(k, []), y.get(k, [])) for k in keys}
    separate = sorted(k for k in keys if set(x.get(k, [])) != set(y.get(k, [])))
    singles = sorted(k for k in keys if (x.get(k) or y.get(k)) and not both[k])
    rows = []
    for r in (a, b):
        rows.append({(n, tuple(v for _, v in vs)) for n, _, vs in r["owner"] if vs})
    shared = rows[0] & rows[1]
    pair = {n for n, keys in shared if len(keys) >= 2}
    signed = {n for n, keys in shared}
    markers = common(both.get("earlier", []), both.get("later", []))
    headings = set(markers) | set(both.get("audit_columns", []))
    both.update(signed=sorted(signed), pair=sorted(pair), version=sorted(headings),
                dated=common(both["period"], signed), aligned=common(headings, pair))
    flags = sorted(k for k, v in both.items() if v)
    return dict(flags=flags, different=separate, one_reader=singles, unequal=rows[0] != rows[1],
                owner_pages=both["owner"], signed_pages=sorted(signed), aligned=both["aligned"],
                dated=both["dated"], version=both["version"])


def inspect(item, row, *, extended):
    terms = sorted(set(v[1] for v in row[5]))
    data = {k: locate(item["pages"][k], terms) for k in ENGINES}
    a, b = (data[k] for k in ENGINES)
    report = dict(pages=max(a["pages"], b["pages"]), unequal=a["pages"] != b["pages"], extended=extended,
                  issues=[len(item["issues"][k]) for k in ENGINES], blank=[len(a["blank"]), len(b["blank"])],
                  empty=len(common(a["blank"], b["blank"])),
                  evidence={t: compare(a, b, t) for t in terms}, locations=pin(data))
    return report, data


def totals(files):
    rows = list(files.values())
    kinds = [v for r in rows for v in r["evidence"].values()]
    return dict(paths=len(rows), pages=sum(f["pages"] for f in rows), terms=len(kinds),
                flags=Counter(k for r in kinds for k in r["flags"]),
                separate=Counter(k for r in kinds for k in r["one_reader"]),
                layout=sum(bool(r["different"]) for r in kinds), unequal=sum(f["unequal"] for f in rows),
                signed_difference=sum(r["unequal"] for r in kinds),
                blank=[sum(f["blank"][j] for f in rows) for j in (0, 1)],
                empty=sum(r["empty"] for r in rows), has_empty=sum(bool(r["empty"]) for r in rows),
                extended=sum(r["extended"] for r in rows), warnings=sum(any(r["issues"]) for r in rows))


def report(base, group, cache, *, refresh=False, progress=False, save=False):
    top = base / ROOT / FOLDER_NAME
    manifest = check(group, json.loads((top / (group + ".json")).read_bytes()))
    refs = ledger(base, group)
    require(pin(refs) == REFERENCES[group], "Different archive")
    entries, detail = {}, {}
    for path, row in sorted(manifest.items()):
        file, sha = resolve(path, site(base, group))
        require(sha == refs[path][0], "Different input")
        first, key = cached(file, sha, cache, refresh=refresh)
        extended = path in LONG
        item, output = (supplement(path, file, first, cache.parent, refresh=refresh)
                        if extended else (first, key))
        record, data = inspect(item, row, extended=extended)
        detail[path] = data
        entries[path] = dict(source=sha, native=key, text=output, **record)
        if progress and (len(entries) == 1 or len(entries) % 10 == 0):
            print("located", group, len(entries), sum(r["pages"] for r in entries.values()), flush=True)
    private = dict(records=detail, group=group, provider_values_used=False, **LOCKS)
    result = dict(group=group, receipt=REFERENCES[group], manifest=pin(manifest), versions=VERSIONS,
                  locations=pin(private), records=entries, provider_values_used=False, **LOCKS)
    proof = pin(result)
    if save:
        require(persist(top / "private-locations", private) == result["locations"], "Changed page locations")
        require(persist(top / EVIDENCE, result) == proof and load(top / EVIDENCE, proof) == result,
                "Different offline page evidence")
    return dict(proof=proof, group=group, counts=totals(entries), provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("group", choices=sorted(AREAS))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
