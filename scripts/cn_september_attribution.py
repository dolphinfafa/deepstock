"""Distinguish exact September comparisons from single quarters, combined scopes and competing readings."""
from __future__ import annotations

from collections import Counter
import re

from deepstock.data.store import digest
from scripts.cn_comparative_fields import amounts, cells
from scripts.cn_comparative_scope import READERS, pin, require
from scripts.cn_prior_fields import company
from scripts.cn_prior_text import cached
from scripts.cn_public_reports import resolve
from scripts.cn_september_lines import HEADER, extract, material, rows, visible
from scripts.capture_cn_advanced_documents import observation
from scripts.report_cn_correction_evidence import amount


EXACT = "".join(HEADER)
GROUP = re.compile("\u5408\u5e76\u5229\u6da6\u8868")
CURRENCY = re.compile(r"(?:\u5355\u4f4d:(\u5143|\u5343\u5143|\u767e\u4e07\u5143|\u4e07\u5143)\u5e01\u79cd:\u4eba\u6c11\u5e01|\u5355\u4f4d:\u4eba\u6c11\u5e01(\u5143|\u5343\u5143|\u767e\u4e07\u5143|\u4e07\u5143))(?:\u5ba1\u8ba1\u7c7b\u578b:\u672a\u7ecf\u5ba1\u8ba1)?$")
SCALES = {"\u5143": 1, "\u5343\u5143": 1000, "\u4e07\u5143": 10000, "\u767e\u4e07\u5143": 1000000}
BREAK = re.compile(r"(?:\u5229\u6da6\u8868|\u73b0\u91d1\u6d41\u91cf\u8868|\u8d44\u4ea7\u8d1f\u503a\u8868|\u6743\u76ca\u53d8\u52a8\u8868|\u8c03\u6574\u524d|\u8c03\u6574\u540e|\u91cd\u8ff0|\u66f4\u6b63\u524d|\u6a21\u62df|\u5907\u8003|\u6bcd\u516c\u53f8\u62a5\u8868|\u9879\u76ee\u672c\u671f\u91d1\u989d)")
LATER = re.compile(r"\u516d\u3001(?:\u6bcf\u80a1\u6536\u76ca|\u5176\u4ed6\u7efc\u5408\u6536\u76ca\u7684\u7a0e\u540e\u51c0\u989d)")
HEAD = re.compile(r"(?:[0-9]{4}\u5e741-9\u6708)?\u7f16\u5236\u5355\u4f4d:(.{3,75}?\u80a1\u4efd\u6709\u9650\u516c\u53f8)(?:[0-9]{4}\u5e741-9\u6708)?$")


def headers(pages):
    result = []
    for number, raw in enumerate(pages, 1):
        if "\u5408" not in raw:
            continue
        text = visible(raw)
        for occurrence in GROUP.finditer(text):
            end = text.find("\u4e00\u3001\u8425\u4e1a", occurrence.end(), occurrence.end() + 330)
            if end < 0:
                continue
            start = text.find("\u9879\u76ee", occurrence.end(), end)
            if start < 0:
                continue
            head = text[start:end]
            if head != EXACT:
                shape = "other"
                if "7-9\u6708" in head:
                    shape = "other_cumulative" if "1-9\u6708" in head else "only_quarter"
                result.append([number, shape, pin(head)])
            else:
                result.append([number, "exact", pin(head)])
    return result


def eligibility(text, name, period):
    """Require the exact company printed on the title page as well as on the statement itself."""
    text = visible(text)
    start = text.find(EXACT)
    lead = text[:start].rpartition("\u5408\u5e76\u5229\u6da6\u8868")
    if start < 0 or not lead[1] or len(lead[2]) > 170 or BREAK.search(lead[2]):
        return "title", None
    unit = CURRENCY.search(lead[2])
    if not unit:
        return "currency", None
    credit = lead[2][:unit.start()]
    publisher = HEAD.fullmatch(credit)
    if not publisher or not name or pin(publisher[1]) != name:
        return "company", None
    dates = re.findall(r"([0-9]{4})\u5e74(?:\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a|\u7b2c3\u5b63\u5ea6\u62a5\u544a|1-9\u6708)", "".join((lead[0], credit)))
    if set(dates) != {period[:4]} or not period.endswith("0930"):
        return "year", None
    return "valid", SCALES[unit[1] or unit[2]]


def scope(texts, start, stop):
    """The first post-profit section must still be inside the original consolidated statement."""
    block = visible("".join(texts[start-1:stop]))
    left = block.find(EXACT)
    if left < 0:
        return False
    body = block[left+len(EXACT):]
    end = LATER.search(body)
    return bool(end and not BREAK.search(body[:end.start()]) and body[:end.start()].count("\u4e94\u3001\u51c0") == 1)


def fen(raw, scale):
    """Retain exact signed integers, never round a PDF amount or convert a blank to zero."""
    negative = raw.startswith("-")
    integer, point, fraction = raw.removeprefix("-").replace(",", "").partition(".")
    require(integer.isdecimal() and (not point or 1 <= len(fraction) <= 2), "Ambiguous monetary token")
    return (-1 if negative else 1) * (int(integer) * 100 + int(fraction.ljust(2, "0"))) * scale


def arithmetic(tokens, scale):
    require(len(tokens) == 3 and all(len(r) == 4 for r in tokens), "Missing income attribution cells")
    money = [[fen(w, scale) for w in line] for line in tokens]
    agrees = [total == parent + minority for total, parent, minority in zip(*money, strict=True)]
    return dict(balanced=agrees, amounts=[[amount(v) for v in row] for row in money],
                precision=[[len(v.partition(".")[2]) for v in row] for row in tokens],
                negative_zero=any(w.startswith("-") and not fen(w, scale) for row in tokens for w in row))


def original(row):
    old = amounts(cells(row, include_layout=True))
    if old["conflicting"]:
        return "conflict"
    return "paired" if old["compared"] else "current_only" if old["current"] else "missing"


def compare(row, findings):
    """Retain every overlap, including any before-adjustment evidence."""
    positions = cells(row, include_layout=True)
    current, previous = findings["amounts"][1][2:]
    new = [current, previous]
    same = any(v[3:5] == new for v in positions)
    earlier = any(v[3] == current and v[5] == previous for v in positions)
    current_issue = any(v[3] != current for v in positions)
    earlier_issue = any(v[4] and v[4] != previous for v in positions)
    return dict(common=same, before=earlier, current_conflict=current_issue, prior_conflict=earlier_issue,
                competing=bool(row["conflict"] and any(row["conflict"])), register=pin(positions))


def recover(file, root, row, page, *, refresh=False):
    group = []
    proof = []
    result = None
    for number in range(page, min(page + 3, row["pages"] + 1)):
        obj = material(file, row["source"], number, root, refresh=refresh)
        proof.append([number, pin(obj)])
        group.append(rows(obj, number))
        result = extract(group[0], [r for t in group[1:] for r in t])
        if result[0] not in {"short", "net_count", "label"}:
            break
    return result, proof


def evidence(row, texts, file, root, *, refresh=False):
    expected = {name: headers(texts[name]) for name in READERS}
    evidence = dict(headings=expected)
    shapes = list(expected.values())
    if not any(any(h[1] == "exact" for h in seq) for seq in shapes):
        return "different" if any(shapes) else "no_heading", evidence
    if not shapes[0] == shapes[1] or len(shapes[0]) != 1:
        return "header_conflict", evidence
    page = shapes[0][0][0]
    status, name = company(*(row[reader]["identity"] for reader in READERS))
    require((status, name) == (row["status"], row["name"]), "September identity changed")
    tests = [list(eligibility(texts[reader][page-1], name, row["period"])) for reader in READERS]
    evidence.update(issuer=tests)
    (decision, trace), captured = recover(file, root, row, page, refresh=refresh)
    tokens = trace.pop("tokens", [])
    evidence.update(grid=decision, proof=captured, trace=trace)
    if decision != "matched":
        return decision, evidence
    stop = trace["positions"][-1]["label"][-1][0]
    if tests[0] != tests[1] or tests[0][0] != "valid":
        return "heading_disagreement" if tests[0] != tests[1] else tests[0][0], evidence
    if not all(scope(texts[k], page, stop) for k in READERS):
        return "scope", evidence
    scale = tests[0][1]
    readings = arithmetic(tokens, scale)
    check = compare(row, readings)
    evidence.update(scale=scale, findings=readings, comparison=check)
    if not all(readings["balanced"]) or readings["negative_zero"]:
        return "arithmetic", evidence
    if check["current_conflict"] or check["prior_conflict"] or check["competing"]:
        return "conflict", evidence
    if status != "direct":
        return "issuer", evidence
    return "confirmed" if check["common"] else "additional", evidence


def inspect(path, row, stores, native, root, *, refresh=False):
    source = resolve(path, stores)
    require(source and observation(*source)[0] == row["source"] and row["period"].endswith("0930"),
            "Wrong September original")
    item, stamp = cached(*source, native)
    require(stamp == row["proof"] and item["source"] == row["source"]
            and row["complete"] == (not any(item["issues"].values()) and
                len(item["pages"]["pdfium"]) == len(item["pages"]["pypdf"]) > 0), "Different September readings")
    result, facts = "incomplete", {}
    if row["complete"]:
        result, facts = evidence(row, item["pages"], source[0], root, refresh=refresh)
    require(digest(source[0]) == row["source"], "September file changed")
    return dict(code=row["code"], period=row["period"], source=row["source"], native=stamp,
                status=row["status"], previous=original(row), record=pin(row), result=result, **facts)
