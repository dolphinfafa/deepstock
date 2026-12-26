"""Check the missing dated C1 components against dated alternative publications. No backfills."""
from __future__ import annotations

import argparse
from collections import Counter
from itertools import accumulate
import json
from pathlib import Path
import re

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_public_reports import collect, resolve
from scripts.report_cn_component_catalog import DOCUMENTS, INVENTORY, SUPPLEMENTARY, plan, roots
from scripts.report_cn_component_coverage import parent_row
from scripts.report_cn_correction_evidence import amount, pin, values
from scripts.report_cn_interim_comparisons import check_entry, extract, headers, naming, norm
from scripts.report_cn_statement_evidence import require


def location(pages, pg, ln):
    require(0 < pg <= len(pages), "No cited page")
    lines = pages[pg - 1].splitlines()
    require(0 < ln <= len(lines), "No cited row")
    text = lines[ln - 1]
    column = list(values(text))
    require(column, "No signed amounts")
    h, near = headers(pages, pg, ln)
    return column, h, near, lines


def between_lines(lines, n):
    """The two amounts occupy their own line in one comparative statement."""
    return (0 < n < len(lines) - 1
            and norm(lines[n - 1]) == "1.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6(\u51c0\u4e8f"
            and norm(lines[n + 1]) == "\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)"
            and re.fullmatch(r"[+\-,.0-9]+", norm(lines[n]))
            and len(list(values(lines[n]))) == 2)


def parent_amount(pages, pg, ln, count, col, token, context, *, statement=False):
    amounts, head, recent, lines = location(pages, pg, ln)
    require(len(amounts) == count and 0 <= col < count and amount(amounts[col]) == token
            and (parent_row(lines, ln - 1) or (statement and between_lines(lines, ln - 1))), "Unverified labelled amount")
    title = head[:220] if statement else recent
    require(all(k in title for k in context), "Different unit, period or column")
    return [pg, ln, col + 1, count]


def rolled(quarters, expected, full):
    require(len(quarters) == 4 and len(expected) == 3
            and all(type(n) is int for n in quarters), "Missing discrete quarter")
    signed = [amount(v) for v in accumulate(quarters)]
    require(signed == [*expected, full], "Discrete quarters and cumulative columns differ")
    return signed


def annual(pages, targets, full):
    amounts, _, near, lines = location(pages, 8, 26)
    require("600677" in norm(pages[0]) and "2017\u5e74\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6570\u636e" in near and "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01" in near
            and "\u7b2c\u4e00\u5b63\u5ea6\u7b2c\u4e8c\u5b63\u5ea6\u7b2c\u4e09\u5b63\u5ea6\u7b2c\u56db\u5b63\u5ea6" in near and
            "(1-3\u6708\u4efd)(4-6\u6708\u4efd)(7-9\u6708\u4efd)(10-12\u6708\u4efd)" in near and parent_row(lines, 25),
            "Unverified quarterly table")
    signed = rolled(amounts, targets, full)
    positions = [parent_amount(pages, 72, 50, 2, 0, full, ["\u5408\u5e76\u5229\u6da6\u8868", "2017\u5e741\u201412\u6708", "\u5355\u4f4d:\u5143", "\u672c\u671f\u53d1\u751f\u989d"],
                               statement=True)]
    return dict(annual=positions, quarters=[8, 26], cumulative=signed)


def comparative(pages, token):
    return [parent_amount(pages, 1, 40, 6, 5, token, ["\u5355\u4f4d:\u5143", "2010\u5e741-9\u6708", "2011\u5e741-9\u6708",
                                                            "\u8c03\u6574\u524d\u8c03\u6574\u540e"]),
            parent_amount(pages, 11, 33, 4, 2, token, ["\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868", "2011\u5e741-9\u6708", "\u5355\u4f4d:\u5143",
                                                       "\u5408\u5e76\u6bcd\u516c\u53f8\u5408\u5e76\u6bcd\u516c\u53f8"], statement=True)]


def spring(pages, code, token):
    pg, line, column, summary = {"600734": (13, 47, 0, 44), "603863": (14, 14, 1, 43)}[code]
    return [parent_amount(pages, 3, summary, 2, column, token, ["\u5355\u4f4d:\u5143", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b"]),
            parent_amount(pages, pg, line, 2, column, token, ["\u5408\u5e76\u5229\u6da6\u8868", "2020\u5e741", "\u5355\u4f4d:\u5143", "2020\u5e74\u7b2c\u4e00\u5b63\u5ea6",
                                                               "2019\u5e74\u7b2c\u4e00\u5b63\u5ea6"], statement=True)]


def listing(pages, token):
    context = ["\u5355\u4f4d:\u5143", "2015\u5e74\u7b2c\u4e00\u5b63\u5ea6\u672a\u7ecf\u5ba1\u8ba1", "2015\u5e741-3\u67082014\u5e741-3\u6708"]
    return [parent_amount(pages, n, m, 2, 0, token, context) for n, m in ((13, 12), (23, 3))]


def earlier(pages, notice, token):
    text = norm("".join(notice))
    require("2019\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u90e8\u5206\u8d22\u52a1\u6570\u636e\u7684\u66f4\u6b63\u516c\u544a" in text and "2019\u5e744\u670830\u65e5" in text and
            "\u9664\u4e0a\u8ff0\u66f4\u6b63\u7684\u5185\u5bb9\u5916,\u539f\u516c\u544a\u5176\u4ed6\u5185\u5bb9\u4e0d\u53d8" in text and "\u51c0\u5229\u6da6" not in text and
            text.count("\u5408\u5e76\u5229\u6da6\u8868:\u672c\u671f\u53d1\u751f\u989d\u8d22\u52a1\u8d39\u7528") == 2, "Unverified correction scope")
    return [parent_amount(pages, 7, 17, 2, 0, token, ["2019\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a", "\u672c\u62a5\u544a\u671f\u4e0a\u5e74\u540c\u671f", "\u8425\u4e1a\u6536\u5165(\u5143)"]),
            parent_amount(pages, 28, 37, 2, 0, token, ["\u5408\u5e76\u5229\u6da6\u8868\u5355\u4f4d:\u5143", "\u672c\u671f\u53d1\u751f\u989d\u4e0a\u671f\u53d1\u751f\u989d"], statement=True)]


def supplement(before, after, notice, token):
    s = norm("".join(notice))
    require("2018\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u4e2d\u73af\u5883\u4fdd\u62a4\u90e8\u95e8\u516c\u5e03\u7684\u91cd\u70b9\u6392\u6c61\u5355\u4f4d\u7684\u73af\u4fdd\u60c5\u51b5" in s and
            "\u9664\u4e0a\u8ff0\u8865\u5145\u5185\u5bb9\u5916,\u516c\u53f82018\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u5176\u4ed6\u5185\u5bb9\u672a\u53d1\u751f\u53d8\u5316" in s, "Unverified supplemental notice")
    return [[parent_amount(p, 5, 18, 2, 0, token, ["\u5355\u4f4d:\u5143", "\u672c\u62a5\u544a\u671f", "\u4e0a\u5e74\u540c\u671f(1-6\u6708)"]),
             parent_amount(p, 43, 10, 2, 0, token, ["\u5408\u5e76\u5229\u6da6\u8868", "2018\u5e741\u20146\u6708", "\u5355\u4f4d:\u5143", "\u672c\u671f\u53d1\u751f\u989d"],
                           statement=True)] for p in (before, after)]


def corrected(pages, notice, token):
    require("2020\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u7684\u66f4\u6b63\u516c\u544a" in norm(notice[0]), "Wrong correction")
    return [*spring(pages, "600734", token),
            parent_amount(notice, 2, 34, 2, 0, token, ["\u66f4\u6b63\u540e:", "\u5355\u4f4d:\u5143", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b"])]


def affected(rows, key, disclosed):
    code, period, stamp, token = key
    cuts = [[r["cut"], r["category"]] for r in rows if code == r["c"][:6]
            and any((p, d, t) == (period, stamp, token) for _, p, d, t, *_ in r["terms"])]
    require(cuts and all(stamp < cut and disclosed < cut for cut, _ in cuts),
            "Later report or missing issuer-month")
    return sorted(cuts)


MISSING = "4e787447ca0824dc78473416986b2429552ebe14bcc4523323a1ba3f5bd108e0"
TITLES = {
    "60133792": ("000066", "20111029", "unmarked"),
    "1206166716": ("002450", "20190430", "cancelled"),
    "1206457842": ("002450", "20190718", "revised"),
    "1204616257": ("600677", "20180412", "unmarked"),
    "1207961100": ("600734", "20200629", "revised"),
    "1207961098": ("600734", "20200629", "revised"),
    "1201012577": ("603227", "20150514", "unmarked"),
    "1207671444": ("603863", "20200429", "unmarked"),
    "1205304880": ("600881", "20180818", "unmarked"),
    "1205431520": ("600881", "20180913", "revised"),
    "1205431519": ("600881", "20180913", "unmarked"),
}
ALTERNATIVE = {
    "000066": ("adjusted_comparison", ["60133792"]),
    "002450": ("cancelled_and_scope", ["1206166716", "1206457842"]),
    "600677": ("annual_quarters", ["1204616257"]),
    "600734": ("revised_after_stamp", ["1207961100", "1207961098"]),
    "603227": ("unaudited_listing", ["1201012577"]),
    "603863": ("later_comparison", ["1207671444"]),
}
COVERS = {"000066": "\u4e2d\u56fd\u957f\u57ce\u8ba1\u7b97\u673a\u6df1\u5733\u80a1\u4efd\u6709\u9650\u516c\u53f82011\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u5168\u6587",
          "002450": "\u5eb7\u5f97\u65b0\u590d\u5408\u6750\u6599\u96c6\u56e2\u80a1\u4efd\u6709\u9650\u516c\u53f82019\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u5168\u6587"}


def publication(stores, entry, name):
    code, day, label = TITLES[name]
    require(Path(entry[1]).stem == name and check_entry(entry[:4], code, day) and naming(entry) == label,
            "Different issuer or title classification")
    file, sha = resolve(entry[1], stores)
    pages = extract(file)
    front = norm("".join(pages[:5]))
    code_found = bool(re.search(r"(?<!\d)" + code + r"(?!\d)", front))
    if name in ("60133792", "1206166716"):
        require(COVERS[code] in norm(pages[0]), "Wrong full company and fiscal period")
    else:
        require(code_found, "Unidentified publication")
    return pages, dict(path=entry[1], day=day, label=label, digest=sha, printed_code=code_found)


def report(base, *, save=False):
    _, rows, keys, entries = plan(base)
    inv = collect(list(entries), base / DOCUMENTS, roots(base), "components")
    require(inv == INVENTORY and set(SUPPLEMENTARY) <= entries.keys(), "Different alternative documents")
    stores = roots(base) + [base / DOCUMENTS]
    gaps = sorted(k for k, v in keys.items() if not any(check_entry(r[:4], r[0]) == k[2] for r in v))
    require(pin(gaps) == MISSING and len(gaps) == 8 and {k[0] for k in gaps} == ALTERNATIVE.keys(),
            "Changed population lacking exact full reports")
    pages, facts = {}, {}
    for path, entry in entries.items():
        name = Path(path).stem
        if name in TITLES:
            require(name not in pages, "Repeated report")
            pages[name], facts[name] = publication(stores, entry, name)
    require(facts.keys() == TITLES.keys(), "Incomplete special set")
    checks = []
    for code, (reason, titles) in ALTERNATIVE.items():
        docs = [pages[n] for n in titles]
        group = [k for k in gaps if k[0] == code]
        disclosed = max(facts[n]["day"] for n in titles)
        value = group[0][-1]
        if code == "600677":
            totals = [k for k in keys if k[:3] == (code, "20171231", disclosed)]
            require(len(totals) == 1 and [k[1][-4:] for k in group] == ["0331", "0630", "0930"],
                    "Different annual checks")
            support = annual(docs[0], [k[-1] for k in group], totals[0][-1])
        elif code == "000066":
            support = comparative(docs[0], value)
        elif code == "603863":
            support = spring(docs[0], code, value)
        else:
            support = {"600734": corrected, "603227": listing, "002450": earlier}[code](*docs, value)
        for key in group:
            checks.append(dict(code=key[0], period=key[1], vendor=key[2], disclosure=disclosed, reason=reason,
                               token=key[3], months=affected(rows, key, disclosed), citations=support, reports=titles))
    other = [k for k in keys if k[:3] == ("600881", "20180630", "20180818")]
    require(len(other) == 1 and all(k[0] != "600881" for k in gaps), "Different supplement date")
    key = other[0]
    extra = supplement(pages["1205304880"], pages["1205431520"], pages["1205431519"], key[-1])
    # The supplement itself did not exist for the first of the three affected cutoffs.
    periods = affected(rows, key, key[2])
    later_date = facts["1205431519"]["day"]
    later = [d for d, _ in periods if d > later_date]
    counts = Counter(stage for row in checks for _, stage in row["months"])
    unique = {(r["code"], day) for r in checks for day, _ in r["months"]}
    require(len(unique) == sum(counts.values()) == 22 and len(periods) == 3 and len(later) == 2,
            "Changed release and cutoff relationship")
    detail = dict(primary=inv, separate=checks, originals=facts, supplement=extra,
                  supplement_months=periods, supplement_after=later, strategy_input_approved=False,
                  holdout_locked=True, outcomes_examined=False)
    if save:
        persist(base / DOCUMENTS / "alternatives", detail)
    return dict(documents=len(facts), issuers=len(ALTERNATIVE), missing=len(checks), affected=counts,
                types=Counter(r["reason"] for r in checks),
                after_stamp=sum(r["vendor"] < r["disclosure"] for r in checks), evidence=pin(detail),
                supplemented=len(periods), after_supplement=len(later), input_changes=0,
                strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save), sort_keys=True))
