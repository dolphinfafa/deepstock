"""Recheck three September controls in their own units, release order and accounting definitions."""
from __future__ import annotations

from datetime import date
import re
import unicodedata

from scripts.cn_september_attribution import eligibility, fen, headers, scope
from scripts.cn_september_lines import HEADER, address, extract, material, rows, visible
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_statement_evidence import require


OWNER = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"
DISCLOSED = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
AFTER = "\u8c03\u6574\u540e\u8c03\u6574\u524d"
MONEY = re.compile(r"-?[1-9][0-9]{0,2}(?:,[0-9]{3})+\.[0-9]{2}")
# First five years of each issue. Do not infer coupons from a reported difference.
ISSUES = (("13 MTN001", "2013-12-20", 10, 660), ("14 MTN001", "2014-11-14", 17, 545))
GROUP = "\u5408\u5e76\u5229\u6da6\u8868"
OTHER = re.compile(r"\u6bcd\u516c\u53f8\u5229\u6da6\u8868|\u73b0\u91d1\u6d41\u91cf\u8868|\u6bcd\u516c\u53f8\u73b0\u91d1\u6d41\u91cf\u8868|\u6240\u6709\u8005\u6743\u76ca\u53d8\u52a8\u8868")
SECTIONS = ("\u4e00\u3001\u8425\u4e1a\u603b\u6536\u5165", "\u4e8c\u3001\u8425\u4e1a\u603b\u6210\u672c", "\u52a0:\u516c\u5141\u4ef7\u503c\u53d8\u52a8\u6536\u76ca(\u635f\u5931\u4ee5\u201c-\u201d\u53f7\u586b\u5217)", "\u6295\u8d44\u6536\u76ca(\u635f\u5931\u4ee5\u201c-\u201d\u53f7\u586b\u5217)",
            "\u4e09\u3001\u8425\u4e1a\u5229\u6da6(\u4e8f\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)", "\u52a0:\u8425\u4e1a\u5916\u6536\u5165", "\u51cf:\u8425\u4e1a\u5916\u652f\u51fa",
            "\u56db\u3001\u5229\u6da6\u603b\u989d(\u4e8f\u635f\u603b\u989d\u4ee5\u201c-\u201d\u53f7\u586b\u5217)", "\u51cf:\u6240\u5f97\u7a0e\u8d39\u7528", "\u4e94\u3001\u51c0\u5229\u6da6(\u51c0\u4e8f\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)", OWNER, "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca")
ROLES = ("revenue", "cost", "fair", "investment", "operating", "extra", "expense", "total",
         "tax", "net", "parent", "minority")
ORDINALS = (1, 6, 20, 21, 24, 25, 26, 28, 29, 30, 31, 32)
FEN = re.compile(r"-?(?:0|[1-9][0-9]{0,2}(?:,[0-9]{3})*)\.[0-9]{2}")


def four_cells(row, expected):
    """Independently rescan a ruled row. Only complete literal cents or genuinely blank cells are admissible."""
    name, *values = row["physical"]
    require(name == expected and not row["split"] and row["title"].startswith(expected), "Unrelated or split row")
    rest = row["title"][len(expected):]
    literals = []
    for w in values:
        if not w:
            continue
        match = FEN.match(rest)
        require(match and match[0] == w, "Unverified native cents or amount boundary")
        rest = rest[len(w):]
        literals.append(w)
    require(not rest and len(values) == 4 and (len(literals) == 4 or
            expected == SECTIONS[2] and not any(values[:3])), "Unmatched text or missing input")
    return [fen(v, 1) if v else None for v in values]


def sheet(obj):
    grid = rows(obj, 9)
    state, trace = extract(grid, [])
    require(state == "matched" and len(grid) == 40 and grid[0]["physical"] == list(HEADER),
            "Different revision table")
    values, labels = {}, {}
    for i, key, expected in zip(ORDINALS, ROLES, SECTIONS, strict=True):
        require(grid[i]["ordinal"] == i, "Changed row index")
        values[key] = four_cells(grid[i], expected)
        labels[key] = address(grid[i])
    require([values[k] for k in ROLES[-3:]] == [[fen(w, 1) for w in line] for line in trace["tokens"]],
            "Independent sign or attribution changed")
    return values, labels


def checks(fields):
    result = []
    for i in range(4):
        values = [fields[key][i] for key in ROLES]
        sales, cost, fair, gains, operating, extra, expense, total, tax, net, parent, minority = values
        require(all(type(x) is int for j, x in enumerate(values) if j != 2)
                and (fair is None or type(fair) is int), "An empty field is not a zero")
        residual = operating - (sales - cost + gains)
        result.append(dict(unallocated=amount(residual), zero_residual=residual == 0,
                           fair_match=bool(residual == fair) if fair is not None else None,
                           pretax=operating + extra - expense == total, net=total - tax == net,
                           allocation=net == parent + minority))
    return result


def revision(old, new):
    """Compare every column. Never assign an amount to the first version's empty fair value cell."""
    before, after = checks(old), checks(new)
    delta = {key: [i + 1 for i, (a, b) in enumerate(zip(old[key], new[key], strict=True)) if a != b]
             for key in ROLES}
    changes = {k: v for k, v in delta.items() if v}
    require(changes == {k: [4] for k in ("fair", "operating", "total", "net")}
            and all(r["pretax"] and r["net"] for r in before + after)
            and [r["allocation"] for r in before] == [True, True, True, False]
            and all(r["allocation"] for r in after)
            and all(w is None for w in old["fair"]) and new["fair"][:3] == [None] * 3
            and all(r["zero_residual"] for r in before + after[:3]) and after[-1]["fair_match"],
            "Additional or unresolved report discrepancy")
    difference = new["fair"][3]
    require(difference < 0 and all(new[k][3] - old[k][3] == difference for k in ("operating", "total", "net"))
            and old["parent"][3] + old["minority"][3] - old["net"][3] == difference,
            "Revision does not reconcile to one printed signed difference")
    return dict(changes=changes, first=before, later=after, difference=amount(difference), same_parent=True,
                blank_retained=True, before=pin(old), after=pin(new))


def sequential(text):
    result = []
    while match := MONEY.match(text):
        result.append(fen(match[0], 1))
        text = text[len(match[0]):]
    return result, text


def intact(raw, offset, count):
    """Whitespace is meaningful inside a signed amount, including between a minus sign and digits."""
    line = unicodedata.normalize("NFKC", raw).replace("\u2212", "-")
    ids = [i for i, ch in enumerate(line) if not ch.isspace()]
    canonical = visible(raw)
    require(len(ids) == len(canonical), "Ambiguous text normalization")
    for _ in range(count):
        match = MONEY.match(canonical, offset)
        require(match and line[ids[offset]:ids[match.end()-1] + 1] == match[0], "Split sign or money run")
        offset = match.end()


def summary(pages, page, period, multiple):
    """Require a specific year-to-date header, currency and position before reading any values."""
    month = int(period[4:6])
    text = visible(pages[page-1])
    hits = list(re.finditer(DISCLOSED + r"(?=-?\d)", text))
    require(len(hits) == 1, "Ambiguous original summary")
    match, = hits
    lead = text[:match.start()]
    headings = {3: "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b", 6: "\u672c\u62a5\u544a\u671f(1-6\u6708)\u4e0a\u5e74\u540c\u671f",
                9: "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b(1-9\u6708)\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b(1-9\u6708)"}
    i = lead.rfind(headings[month])
    require(i >= 0 and len(lead) - i < 200 and "\u8425\u4e1a\u6536\u5165" in lead[i:] and "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01" in lead
            and (AFTER in lead[i:]) == multiple and "\u8c03\u6574\u524d\u8c03\u6574\u540e" not in lead[i:],
            "Unverified order, unit or reporting period")
    tokens, tail = sequential(text[match.end():])
    if period == "20150930" and page == 3:
        # Require both the end of this position and the next heading across the physical page break.
        require(re.fullmatch(r"-?[0-9]+\.[0-9]{2}", tail)
                and re.match(r"2015\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a[0-9]+/[0-9]+\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664", visible(pages[page])),
                "Wrong next row or continuation")
    else:
        require(re.match(r"-?[0-9]+\.[0-9]{2}\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664", tail), "Invalid end of summary row")
    require(len(tokens) == 2 + int(multiple),
            "Incomplete, shifted or unsigned summary")
    intact(pages[page-1], match.end(), len(tokens))
    return tokens, [page, match.start(), pin(lead[i:])]


def normal(pages, number, period):
    month = int(period[4:6])
    require(month in (3, 6), "Invalid duration for two fields")
    head, tail = map(visible, pages[number-1:number+1])
    require(head.count(GROUP) == 1, "No unique group title")
    block = head.split(GROUP)[1] + tail
    heading = block.split("\u4e00\u3001\u8425\u4e1a\u603b\u6536\u5165")[0]
    column = "\u9879\u76ee\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d" if month == 3 else "\u9879\u76ee\u9644\u6ce8\u672c\u671f\u53d1\u751f\u989d\u4e0a\u671f\u53d1\u751f\u989d"
    require(heading.startswith(period[:4] + "\u5e741-" + str(month) + "\u6708")
            and heading.endswith(column) and "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01" in heading
            and "\u8c03\u6574" not in heading and "\u91cd\u8ff0" not in heading, "Wrong group caption or currency")
    income = OTHER.split(block)[0]
    require(income.count(OWNER) == 1, "Missing group earnings")
    left, right = income.split(OWNER)
    values, rest = sequential(right)
    require(len(values) == 2 and "\u51c0\u5229\u6da6" in left[-186:] and rest.startswith("\u5c11\u6570\u80a1\u4e1c\u635f\u76ca"),
            "Truncated or unrelated profit row")
    at = number + int(OWNER not in head.split(GROUP)[1])
    raw = "".join(pages[number-1:number+1])
    intact(raw, visible(raw).index(GROUP) + len(GROUP) + len(left) + len(OWNER), len(values))
    return values, [number, at, len(left), pin(heading)]


def nominal(period):
    day = date.fromisoformat(period[:4] + "-" + period[4:6] + "-" + period[6:])
    require(day.year in (2014, 2015, 2016) and (day.month, day.day) in {(3, 31), (6, 30), (9, 30)},
            "Outside the registered full-month comparisons")
    issues = [(name, units, rate) for name, start, units, rate in ISSUES if date.fromisoformat(start).year < day.year]
    cents, fraction = divmod(sum(units * 10**10 * rate * day.month for _, units, rate in issues), 12 * 10000)
    require(fraction == 0, "No fractional cents permitted")
    return cents, [name for name, _, _ in issues]


def note(pages):
    text = visible("".join(pages[:7]))
    reference = ("2013\u5e7412\u670820\u65e5\u53d1\u884c\u7b2c\u4e00\u671f10\u4ebf\u5143\u9644\u7279\u6b8a\u6761\u6b3e\u7684\u4e2d\u671f\u7968\u636e,\u4e8e2014\u5e7411\u670814\u65e5\u53d1\u884c\u7b2c\u4e8c\u671f17\u4ebf\u5143"
                 "\u9644\u7279\u6b8a\u6761\u6b3e\u7684\u4e2d\u671f\u7968\u636e")
    section = text.partition(reference)[2][:300]
    start = section.find("\u5176\u4ed6\u6743\u76ca\u5de5\u5177")
    anchor = section.find(DISCLOSED)
    effect = re.search("\u4e2d\u671f\u7968\u636e\u7684?\u5f71\u54cd", section)
    require(text.count(reference) == 1 and effect and 0 <= start < anchor < effect.start(),
            "No explicit link between instruments and summary")
    return pin(section[:effect.end()])


def definitions(period, group, published):
    require(len(group) == 2 and len(published) in (2, 3) and all(type(v) is int for v in group + published),
            "Mismatched durations")
    earlier = str(int(period[:4]) - 1) + period[4:]
    results = {}
    for i, day in enumerate((period, earlier)):
        model, issues = nominal(day)
        delta = group[i] - published[i]
        results["current" if not i else "prior"] = dict(end=day, instruments=issues, printed=amount(group[i]),
                summary=amount(published[i]), difference=amount(delta), pro_rata=amount(model),
                same=delta == 0, exact=delta == model)
    return dict(results, before=amount(published[2]) if len(published) == 3 else None,
                before_differs=published[1] != published[2] if len(published) == 3 else None)


def agreement(pages, period, company, filename, root, source, reader_page, *, refresh=False):
    """Use both full-text orders and the independent physical comparison for every September statement."""
    heads = [headers(q) for q in pages.values()]
    require(len(heads) == 2 and heads[0] == heads[1] and len(heads[0]) == 1, "Mixed statement headings")
    pg = heads[0][0][0]
    multiple = period < "20160101"
    details = [summary(v, reader_page, period, multiple) for v in pages.values()]
    published = details[0][0]
    require(published == details[1][0], "Different summary amounts")
    check = dict(cover=[p[1] for p in details], positions=pin(published))
    evidence = None
    if period.endswith("0930"):
        require(heads[0][0][1] == "exact" and all(
            eligibility(v[pg-1], company, period) == ("valid", 1) for v in pages.values()),
            "Unidentified group or other unit")
        data, proofs, coordinates = [], [], []
        for page in range(pg, pg + 3):
            found = material(filename, source, page, root, refresh=refresh)
            proofs.append(pin(found))
            data.append(found)
            coordinates.append(rows(found, page))
            state, trace = extract(coordinates[0], [line for grid in coordinates[1:] for line in grid])
            if state == "matched":
                break
        require(state == "matched", "Unverified grid")
        stop = trace["positions"][-1]["label"][-1][0]
        require(all(scope(v, pg, stop) for v in pages.values()), "Intervening statement or adjustment")
        tokens = trace.pop("tokens")
        group = [fen(w, 1) for w in tokens[1][2:]]
        check.update(table=trace, pages=proofs, cells=pin(tokens))
        evidence = data[0]
    else:
        found = [normal(v, pg, period) for v in pages.values()]
        group = found[0][0]
        require(group == found[1][0], "Different group readings")
        check.update(positions_income=[w[1] for w in found], cells=pin(group))
    return published, group, check, evidence
