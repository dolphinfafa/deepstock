"""Compare both versions and the issuer's correction at original printed positions. No provider comparison."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.capture_cn_tied_quarter import (
    A, B, LETTER, C, D, DEFAULT, FOLDER, SAFETY, collect, persist, pin, require, resolve, stores,
)
from scripts.cn_prior_annual_fields import signed
from scripts.cn_prior_text import VERSIONS, cached
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_dated_repairs import load
from scripts.report_cn_interim_comparisons import norm

RECEIPT = "0954c94d352aacb66631f509e8dc2edc1f15aef85c4837e5b6075735f36d19dc"
CHECKED = "840a9342a05004e7492485258e3900fa06062eb73bac36229295c6f154d6aea3"
COMPANY = "\u5e7f\u4e1c\u5e7f\u5dde\u65e5\u62a5\u4f20\u5a92\u80a1\u4efd\u6709\u9650\u516c\u53f8"
PARENT = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6(\u5143)"
ADJUSTED = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca\u7684\u51c0\u5229\u6da6(\u5143)"
HEAD = "\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf"
QUARTER = "\u5408\u5e76\u672c\u62a5\u544a\u671f\u5229\u6da6\u8868"
CUMULATIVE = "\u5408\u5e76\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868"
OWNER = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"
MINORITY = "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca"


def row(lines, label, *, allow_wrap=False):
    """Keep the original line number and explicit signed fields. No amount-based search."""
    locations = [j for j, line in enumerate(lines) if norm(line).startswith(label)]
    require(len(locations) == 1, "Ambiguous parent, minority or total label")
    at = locations[0]
    for j in range(at, min(len(lines), at+3 if allow_wrap else at+1)):
        values = signed(lines[j])
        if values:
            require(len(values) == 2 and (j == at or not any(OWNER in norm(k) or MINORITY in norm(k)
                                                       for k in lines[at+1:j+1])), "Displaced income row")
            return j, values
    require(False, "Missing explicit signed cells")


def summary(page):
    text = norm(page)
    lines = page.splitlines()
    require(HEAD in text and text.count(PARENT) == text.count(ADJUSTED) == 1
            and text.index(HEAD) < text.index(PARENT) < text.index(ADJUSTED), "Wrong summary period or caption")
    i, first = row(lines, PARENT[:-3], allow_wrap=True)
    j, second = row(lines, "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664", allow_wrap=True)
    require(i < j and all(lines[t].count("%") == 2 for t in (i, j)), "Expected two comparison columns")
    return [first, second]


def balanced(total, parent, minority):
    require(len(total) == len(parent) == len(minority) == 2 and
            all(a == b+c for a, b, c in zip(total, parent, minority, strict=True)), "Unbalanced ownership rows")
    return [total, parent, minority]


def allocation(pages, start, heading):
    section = norm(pages[start-1])
    header = section.split(heading)[-1]
    require(section.count(heading) == 1 and "\u5355\u4f4d:\u5143" in header and "\u9879\u76ee\u672c\u671f\u53d1\u751f\u989d\u4e0a\u671f\u53d1\u751f\u989d" in header,
            "Not the consolidated current period followed by its comparative")
    rows = pages[start].splitlines()
    i, totals = row(rows, "\u4e94\u3001\u51c0\u5229\u6da6", allow_wrap=True)
    j, owners = row(rows, OWNER)
    if not any(norm(t).startswith(MINORITY) for t in rows):
        require(start == 21 and j == len(rows)-1, "Unexpected continued minority row")
        rows += pages[start+1].splitlines()[:4]
    k, others = row(rows, MINORITY)
    require(i < j < k <= j+5, "Displaced owner or minority row")
    return balanced(totals, owners, others)


def version(full, brief):
    require(len(full) in (32, 33) and len(brief) == 15
            and all(COMPANY in norm(t[0]) and "2016\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a" in norm(t[0]) for t in (full, brief)),
            "Wrong report or issuer")
    short = summary(brief[2])
    require(summary(full[2]) == short, "Full and short parent amounts disagree")
    q = allocation(full, 21, QUARTER)
    y = allocation(full, 25, CUMULATIVE)
    require([q[1][0], y[1][0]] == short[0], "Quarter or cumulative column displaced")
    return short, q, y


def verify_change(old, new, cells):
    require(len(cells) == 6 and old[0] == new[0] and [t[1] for t in old] == [t[1] for t in new],
            "Changed net profit or comparatives")
    for j in range(2):
        before, shift, after = cells[j*3:j*3+3]
        require([old[j+1][0], new[j+1][0]] == [before, after] and shift and before + shift == after,
                "Wrong issuer allocation revision")
    require(cells[1] == -cells[4], "Change does not conserve consolidated earnings")
    return dict(parent_increased=cells[1] > 0, parent_switch=cells[0]*cells[2] < 0,
                minority_switch=cells[3]*cells[5] < 0, difference=amount(cells[1]))


def notice(pages, before, after):
    require(len(pages) == 3, "Wrong correction length")
    title, middle, last = map(norm, pages)
    require(all(t in title for t in (COMPANY, "\u8bc1\u5238\u4ee3\u7801:002181", "2016\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u5168\u6587\u53ca\u6b63\u6587\u7684\u66f4\u6b63\u516c\u544a",
                                     "2016\u5e7410\u670827\u65e5", "\u5de5\u4f5c\u5931\u8bef", "\u51fa\u73b0\u9519\u8bef", QUARTER, CUMULATIVE))
            and all(t in last for t in ("\u5176\u4ed6\u5185\u5bb9\u4e0d\u53d8", "2016\u5e7410\u670827\u65e5", COMPANY))
            and all(PARENT in t and ADJUSTED in t and "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf" in t for t in (title, middle))
            and all(OWNER in t and MINORITY in t and "\u66f4\u6b63\u524d" in t and "\u66f4\u6b63\u540e" in t for t in (middle, last))
            and middle.count(QUARTER) == middle.count(CUMULATIVE) == 2
            and middle.index(QUARTER) < middle.index(CUMULATIVE) < middle.rindex(QUARTER)
            < middle.index(OWNER) < middle.index(MINORITY) < middle.rindex(CUMULATIVE), "Wrong correction scope")
    a, b, c = [[v for line in page.splitlines() for v in signed(line)] for page in pages]
    require([len(a), len(b), len(c)] == [4, 22, 12] and a == before[0][0] + before[0][1]
            and b[:4] == after[0][0] + after[0][1], "Summary amounts differ from the correction")
    q = verify_change(before[1], after[1], b[10:16])
    y = verify_change(before[2], after[2], c[:6])
    return dict(quarter=q, cumulative=y, before=amount(before[2][1][0]), after=amount(after[2][1][0]),
                same_shift=q["difference"] == y["difference"],
                same_adjusted_shift=all(x-a0 == y0-b0 for x, y0, a0, b0 in
                                         zip(after[0][0], after[0][1], before[0][0], before[0][1], strict=True)),
                signed=pin([before, after, a, b, c]))


def compare(views):
    first = version(views[A], views[B])
    updated = version(views[D], views[C])
    return notice(views[LETTER], first, updated)


def report(base=DEFAULT, *, save=False):
    require(collect(base)["proof"] == RECEIPT, "Changed tied releases")
    source = load(base / FOLDER / "received", RECEIPT)
    roots = stores(base)
    directory = base.parent / "takeover-20261224" / "filing-readers30"
    seen = {}
    both = {"pdfium": {}, "pypdf": {}}
    for path in (A, B, LETTER, C, D):
        primary = path in source["previous"]
        expected = source["previous"][path] if primary else source["added"][path][0]
        file, digest = resolve(path, roots)
        require(digest == expected, "Different release bytes")
        item, proof = cached(file, digest, directory / ("advanced" if primary else "tied60"))
        require(not any(item["issues"].values()) and item["readers"] == VERSIONS, "Incomplete title or table")
        seen[path] = proof
        for reader in both:
            both[reader][path] = item["pages"][reader]
    first, second = [compare(v) for v in both.values()]
    require(first == second and first["before"] != first["after"], "Inconsistent two-reader evidence")
    packet = dict(source=RECEIPT, host="quantitative", versions=VERSIONS, texts=seen, compared=first, **SAFETY)
    require(pin(packet) == CHECKED, "Changed tied evidence")
    if save:
        persist(base / FOLDER / "checked", packet)
    return dict(proof=pin(packet), **{k: v for k, v in first.items() if k not in ("before", "after", "signed")}, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
