"""Verify a split third-quarter statement or a two-column income statement on retained pages."""
from __future__ import annotations

import re

from scripts import cn_statement_captions as captions, cn_statement_units as units, cn_unshared_income as income
from scripts.cn_comparative_flow import explicit, heading
from scripts.cn_comparative_scope import READERS, pin, require

QUARTER = "\u5408\u5e76\u672c\u62a5\u544a\u671f\u5229\u6da6\u8868"
TO_DATE = re.compile(r"\u5408\u5e76\u5e74\u521d(?:\u81f3|\u5230)\u62a5\u544a\u671f\u671f?\u672b\u5229\u6da6\u8868")
YUAN = "\u5355\u4f4d:\u5143"
GENERAL = "\u5408\u5e76\u5229\u6da6\u8868"
PREFIX = re.compile(r"^(?:[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341\d]+[.\u3001])?")


def starts(rows, engine, period):
    titles = [(i, name) for i, r in enumerate(rows) if (name := explicit(r["text"], engine))]
    if period.endswith("0930"):
        if len(titles) != 2 or titles[0][1] != QUARTER or not TO_DATE.fullmatch(titles[1][1]):
            return "september_titles"
        # Some runs omit the pages of the standalone parent-only statement.
        # Accept an intervening standalone heading or the exact numbered pair 3 and 5.
        marked = [re.fullmatch(r"([35])[.\u3001]" + re.escape(name), rows[i]["text"]) for i, name in titles]
        if not (all(marked) and [m[1] for m in marked] == ["3", "5"]):
            if not any(heading(r["text"]) == "solo" for r in rows[titles[0][0]+1:titles[1][0]]):
                return "no_separator"
        if rows[titles[0][0]]["page"] >= rows[titles[1][0]]["page"]:
            return "sequence"
    elif len(titles) != 1 or titles[0][1] != GENERAL:
        return "titles"
    if any(PREFIX.sub("", rows[i]["text"]) != name for i, name in titles):
        return "unclear_title"
    return titles


def pair_head(rows, period):
    """Bind the pair to the report period. Require a separately printed unit and no other header."""
    times, marks, issuers = [], [], []
    at = 0
    for row in rows:
        line = row["text"]
        if line in units.duration(period):
            times.append(line)
        else:
            match = units.PREPARER.match(line)
            if match:
                issuers.append(match[1])
                line = line[match.end():]
            if line:
                if line != YUAN and not income.UNITS.fullmatch(line):
                    break
                marks.append(line)
        at += 1
    if len(times) > 1 or len(issuers) > 1 or len(marks) != 1:
        return "unit_or_date"
    if period.endswith("0930"):
        options = [("\u9879\u76ee", *v) for v in income.BASIC]
    else:
        options = list(units.layouts(period))
    choices = [(fields, spans) for fields in options if (spans := income.bounds(rows[at:], fields))]
    if len(choices) != 1:
        return "pair_columns"
    names, spans = choices[0]
    require(len(spans) >= 3 and len(names) == len(spans), "Missing column boundaries")
    mode = ("split" if period.endswith("0930") else "interval" if times or names[-2].startswith(period[:4])
            else "cover")
    return dict(width=2, scale=1, positions=spans[-2:], left=spans[-3][-1],
                issuer=pin(issuers[0]) if issuers else None, mode=mode, simple=marks[0] == YUAN,
                evidence=pin([period, times, marks, issuers, names, mode]))


def view(points, period, engine):
    rows = income.make_lines(points, engine)
    titles = starts(rows, engine, period)
    if isinstance(titles, str):
        return titles
    start, _ = titles[-1]
    end = next((i for i in range(start+1, len(rows)) if heading(rows[i]["text"])), len(rows))
    section = rows[start+1:end]
    sales = captions.income_start(section)
    if not sales:
        return "sales"
    at, wrapped, left = sales
    if not at or rows[start]["page"] != section[at]["page"]:
        return "page"
    head = pair_head(section[:at], period)
    if isinstance(head, str):
        return head
    if wrapped and left >= head["positions"][0][0]:
        return "sales_position"
    head["evidence"] = pin([head["evidence"], [[rows[i]["page"], name] for i, name in titles], wrapped])
    return dict(head=head, title=rows[start]["page"], rows=section[at:])


MERGER = "\u5176\u4e2d:\u88ab\u5408\u5e76\u65b9\u5728\u5408\u5e76\u524d\u5b9e\u73b0\u7684\u51c0\u5229\u6da6"


def positions(rows):
    """Permit just the subordinate merger line between net profit and its allocations."""
    ordinary = captions.positions(rows)
    if ordinary != "order":
        return ordinary
    result = units.locate(rows)
    if isinstance(result, str):
        return ordinary
    net, owner, minority = result
    inside = rows[net["stop"]+1:owner["start"]]
    if not 1 <= len(inside) <= 3 or net["line"]["page"] != owner["line"]["page"]:
        return ordinary
    if "".join(t["text"] for t in inside) != MERGER:
        return ordinary
    return result


def pair(points, period):
    require(tuple(READERS) == ("pdfium", "pypdf") and period[4:] in income.FISCAL, "Different reader or quarter")
    tables = [view(points, period, r) for r in READERS]
    result = units.reconcile(points, tables, False, positions)
    if result["result"] == "exact":
        head = tables[0]["head"]
        return dict(result, mode=head["mode"], simple=head["simple"])
    return result


def readings(points, period):
    """Select the route by printed format, before any comparison to a requested value."""
    original = income.read(points, period)
    first = original["status"]
    readings = {"native": original}
    if first in units.SOURCE:
        readings["units"] = units.check(points, period, first)
    if first in captions.ELIGIBLE:
        readings["caption"] = captions.check(points, period, first)
    if first in ("period", "currency", "multiple", "no_sales"):
        readings["two_column"] = pair(points, period)
    accepted = {}
    for key, item in readings.items():
        if key == "native" and first == "matched":
            printed = item["pair"]
        elif item.get("result") == "exact":
            require(item["step_fen"] == 1 and not any(item["residual"]), "Rounded or unbalanced allocation")
            printed = item["printed"]
        else:
            continue
        accepted[key] = dict(printed=printed, issuer=item["issuer"], title=item["title"],
                             page=item["page"], width=item["columns"], mode=item.get("mode", "interval"),
                             yuan=item.get("simple", False))
    kind = ("different" if len({pin(x) for x in accepted.values()}) > 1 else
            "verified" if accepted else "none")
    return dict(status=kind, original=first, proofs={k: pin(v) for k, v in readings.items()},
                routes={k: v["result"] for k, v in readings.items() if k != "native"}, tables=accepted)
