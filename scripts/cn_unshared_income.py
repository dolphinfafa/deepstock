"""Read only complete, unscaled CNY consolidated tables from the previously fixed physical intervals."""
from __future__ import annotations

import re

from scripts.cn_comparative_flow import LITERAL, PAIRED, SALES, axes, explicit, heading
from scripts.cn_comparative_scope import READERS, pin, require
from scripts.report_cn_correction_evidence import amount


LABELS = {
    "net": re.compile(r"[\u56db\u4e94\u516d]\u3001\u51c0\u5229\u6da6"),
    "parent": re.compile(r"(?:1[.\u3001])?\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8(?:\u80a1\u4e1c|\u6240\u6709\u8005|\u666e\u901a\u80a1\u80a1\u4e1c)\u7684\u51c0\u5229\u6da6"),
    "minority": re.compile(r"(?:2[.\u3001])?\u5c11\u6570\u80a1\u4e1c\u635f\u76ca"),
}
LOSS = re.compile(r'\((?:\u51c0)?\u4e8f\u635f\u4ee5[\u201c"][-\u2014\uff0d][\u201d"]\u53f7\u586b\u5217\)$')
DETACHED = re.compile(r"[-+\u2014\uff0d\u2212~()]+")
UNITS = re.compile(r"\u5355\u4f4d:(?:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01|\u4eba\u6c11\u5e01\u5143)(?:\u5ba1\u8ba1\u7c7b\u578b:\u672a\u7ecf\u5ba1\u8ba1)?$")
FISCAL = {"0331": "\u5e74\u7b2c\u4e00\u5b63\u5ea6", "0630": "\u5e74\u534a\u5e74\u5ea6", "0930": "\u5e74\u7b2c\u4e09\u5b63\u5ea6", "1231": "\u5e74\u5ea6"}
BASIC = (("\u672c\u671f\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d"), ("\u672c\u671f\u53d1\u751f\u989d", "\u4e0a\u671f\u53d1\u751f\u989d"), ("\u672c\u671f\u6570", "\u4e0a\u5e74\u540c\u671f\u6570"),
         ("\u672c\u671f\u91d1\u989d", "\u4e0a\u5e74\u540c\u671f\u91d1\u989d"), ("\u672c\u671f\u91d1\u989d", "\u53bb\u5e74\u540c\u671f\u91d1\u989d"))
ANNUAL = (("\u672c\u5e74\u91d1\u989d", "\u4e0a\u5e74\u91d1\u989d"), ("\u672c\u5e74\u53d1\u751f\u989d", "\u4e0a\u5e74\u53d1\u751f\u989d"))
SCALE = re.compile("\u5343\u5143|\u4e07\u5143|\u767e\u4e07\u5143|\u4ebf\u5143|\u5343\u4eba\u6c11\u5e01|\u767e\u4e07\u4eba\u6c11\u5e01")


def make_lines(pages, reader):
    rows = []
    for p, engines in sorted(pages.items()):
        for at, (y, row) in enumerate(axes(engines[reader])):
            runs = [(x, t) for x, t in row if t]
            if runs:
                rows.append(dict(page=p, line=at, y=y, runs=runs, text="".join(t for x, t in runs)))
    return rows


def headers(period):
    """Candidate column titles depend only on the period, never on the monetary cells."""
    year, month = int(period[:4]), period[4:]
    if month == "0930":
        years = (year, year - 1)
        yield PAIRED
        yield ("\u9879\u76ee", *(f"{k}\u5e74\u7b2c\u4e09\u5b63\u5ea6(7-9\u6708)" for k in years), *(f"{k}\u5e74\u524d\u4e09\u5b63\u5ea6(1-9\u6708)" for k in years))
        return
    named = tuple(str(i) + FISCAL[month] for i in (year, year - 1))
    for extra in ((), ("\u9644\u6ce8",), ("\u9644\u6ce8\u4e94",), ("\u9644\u6ce8\u516d",), ("\u9644\u6ce8\u4e03",)):
        for fields in (named, *BASIC, *(ANNUAL if month == "1231" else ())):
            yield ("\u9879\u76ee", *extra, *fields)


def bounds(rows, expected):
    """Find an ordered partition with each text run intact. A run cannot straddle two columns."""
    words = sorted((x, i, j, t) for i, row in enumerate(rows) for j, (x, t) in enumerate(row["runs"]))
    if sum(len(s[-1]) for s in words) != sum(map(len, expected)):
        return
    k, intervals = 0, []
    for field in expected:
        start, size = k, 0
        while k < len(words) and size < len(field):
            size += len(words[k][-1])
            k += 1
        if size != len(field) or (k < len(words) and words[k - 1][0] >= words[k][0]):
            return
        ordered = sorted(words[start:k], key=lambda t: (t[1], t[0], t[2]))
        if "".join(t[-1] for t in ordered) != field:
            return
        intervals.append([words[start][0], words[k-1][0]])
    return intervals


def caption(rows, period):
    year, m = period[:4], int(period[4:6])
    fiscal = {year + "\u5e741-" + str(m) + "\u6708"}
    if m == 12:
        fiscal.add(year + "\u5e74\u5ea6")
    if not rows:
        return "no_header"
    titles = [v["text"].replace("\u2014", "-").replace("\u2013", "-") for v in rows]
    if SCALE.search("".join(titles)):
        return "scaled"
    prefix = 0
    durations, units, issuers = [], [], []
    for j, title in enumerate(titles):
        if title in fiscal:
            durations.append(title)
        elif UNITS.fullmatch(title) or title == "(\u9664\u7279\u522b\u6ce8\u660e\u5916,\u91d1\u989d\u5355\u4f4d\u5747\u4e3a\u4eba\u6c11\u5e01\u5143)":
            units.append(title)
        elif title.startswith("\u7f16\u5236\u5355\u4f4d:") and "\u516c\u53f8" in title and not re.search(r"\u5e01\u79cd|\u5355\u4f4d:", title[5:]):
            issuers.append(title)
        else:
            break
        prefix = j + 1
    if len(durations) != 1:
        return "period"
    if len(units) != 1 or len(issuers) > 1:
        return "currency"
    width = 4 if m == 9 else 2
    found = []
    for expected in headers(period):
        spans = bounds(rows[prefix:], expected)
        if spans:
            found.append((expected, spans))
    if len(found) != 1:
        return "columns"
    expected, spans = found[0]
    return dict(positions=spans[-width:], left=spans[-width-1][-1], width=width,
                duration=pin(durations), currency=pin(units), columns=pin(list(expected)), company=pin(issuers),
                issuer=pin(issuers[0][5:]) if issuers else None)


def value(line, width):
    """Read one full row, returning the label, signed integer fen, and horizontal spans."""
    text = line["text"]
    found = list(LITERAL.finditer(text))
    if (len(found) != width or found[-1].end() != len(text)
            or any(a.end() != b.start() for a, b in zip(found, found[1:]))):
        return
    split = found[0].start()
    starts = {m.start() for m in found}
    positions = []
    previous = -1
    offset = 0
    for x, token in line["runs"]:
        if any(offset < k < offset + len(token) for k in starts):
            return
        if offset in starts:
            if x <= previous:
                return
            positions.append([x, x])
        elif offset >= split:
            if x <= previous or x - previous > 14:
                return
            positions[-1][-1] = x
        previous, offset = x, offset + len(token)
    if len(positions) != width or offset != len(text):
        return
    numbers = [int(m[1] + m[2].replace(",", "") + m[3]) for m in found]
    if any(m[1] and n == 0 for m, n in zip(found, numbers, strict=True)):
        return
    return dict(label=text[:split], amounts=numbers, spans=positions, page=line["page"], number=line["line"],
                y=line["y"], left=max((x for x, t in line["runs"] if x < positions[0][0]), default=-1))


def candidates(rows, width):
    """The caption may wrap across lines. It must remain on one page with exactly one complete amount row."""
    found = {k: [] for k in LABELS}
    for i, first in enumerate(rows):
        if not first["text"].startswith(("\u56db\u3001", "\u4e94\u3001", "\u516d\u3001", "1.", "1\u3001", "2.", "2\u3001", "\u5f52\u5c5e", "\u5c11\u6570")):
            continue
        if i and DETACHED.fullmatch(rows[i-1]["text"]):
            continue
        name, data, boundary = "", None, -1
        for j in range(i, min(i+5, len(rows))):
            row = rows[j]
            if row["page"] != first["page"] or DETACHED.fullmatch(row["text"]):
                break
            if re.search(r"\d\.\d", row["text"]):
                if data is not None:
                    break
                data = value(row, width)
                if data is None:
                    break
                name += data["label"]
                boundary = max(boundary, data["left"])
            else:
                name += row["text"]
                boundary = max(boundary, max(x for x, token in row["runs"]))
            if data is None or j + 1 < len(rows) and DETACHED.fullmatch(rows[j+1]["text"]):
                continue
            for kind, pattern in LABELS.items():
                if pattern.fullmatch(LOSS.sub("", name)):
                    found[kind].append(dict(data, left=boundary, label=pin(name), start=i, stop=j))
                    break
            else:
                continue
            break
    return found


def positions(head, triples):
    columns = [head["positions"], *(r["spans"] for r in triples)]
    spans = [[min(v[0] for v in col), max(v[1] for v in col)] for col in zip(*columns, strict=True)]
    left = max([head["left"], *(r["left"] for r in triples)])
    return left < spans[0][0] and all(b[0] > a[1] for a, b in zip(spans, spans[1:]))


def reconcile(rows, head):
    found = candidates(rows, head["width"])
    for kind, options in found.items():
        if len(options) != 1:
            return "multiple_" + kind if options else "missing_" + kind
    net, parent, minority = triples = [found[k][0] for k in LABELS]
    if not (net["stop"] < parent["start"] <= net["stop"] + 14
            and parent["stop"] + 1 == minority["start"] and parent["page"] == minority["page"]):
        return "order"
    if not positions(head, triples):
        return "alignment"
    sums, parents, others = [v["amounts"] for v in triples]
    if any(t != a + b for t, a, b in zip(sums, parents, others, strict=True)):
        return "attribution"
    return triples


def review(pages, period, reader):
    rows = make_lines(pages, reader)
    heads = [i for i, r in enumerate(rows) if explicit(r["text"], reader)]
    if len(heads) != 1:
        return dict(status="multiple" if heads else "no_heading")
    first = heads[0]
    title = explicit(rows[first]["text"], reader)
    if title != "\u5408\u5e76\u5229\u6da6\u8868" or not re.fullmatch(r"(?:[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341\d]+[.\u3001])?\u5408\u5e76\u5229\u6da6\u8868", rows[first]["text"]):
        return dict(status="scope")
    stop = next((j for j in range(first + 1, len(rows)) if heading(rows[j]["text"])), len(rows))
    sales = next((j for j in range(first+1, min(first+16, stop)) if SALES.search(rows[j]["text"])), None)
    if sales is None or rows[sales]["page"] != rows[first]["page"]:
        return dict(status="no_sales")
    head = caption(rows[first+1:sales], period)
    if isinstance(head, str):
        return dict(status=head)
    located = reconcile(rows[sales:stop], head)
    if isinstance(located, str):
        return dict(status=located)
    n, p, m = located
    if any(not pages.get(i, {}).get(reader) for i in range(rows[first]["page"], m["page"] + 1)):
        return dict(status="empty_page")
    return dict(status="located", title=rows[first]["page"], column=pin([head[k] for k in
                ("duration", "currency", "columns", "company")]), positions=pin({k: v for k, v in head.items() if k != "issuer"}), issuer=head["issuer"],
                detail=pin(located), pages=[r["page"] for r in located], labels=[r["label"] for r in located],
                y=[r["y"] for r in located], x=[[a for a, b in r["spans"]] for r in located],
                monetary=[[amount(v) for v in r["amounts"]] for r in located])


def decision(first, second, period):
    if first["status"] != "located" or second["status"] != "located":
        return dict(status=first["status"] if first["status"] == second["status"] else "readers")
    for key in ("title", "column", "issuer", "pages", "labels", "monetary"):
        if first[key] != second[key]:
            return dict(status="different_" + key)
    if (any(abs(a-b) > 7 for a, b in zip(first["y"], second["y"], strict=True))
            or any(abs(a-b) > 5 for x, y in zip(first["x"], second["x"], strict=True)
                   for a, b in zip(x, y, strict=True))):
        return dict(status="different_position")
    width = 4 if period.endswith("0930") else 2
    require(all(len(a) == width for a in first["monetary"]) and len(first["monetary"]) == 3, "Incomplete columns")
    return dict(status="matched", page=first["pages"][1], title=first["title"],
                issuer=first["issuer"], columns=width, pair=first["monetary"][1][-2:], seal=pin(first["monetary"]))


def read(pages, period):
    findings = [review(pages, period, reader) for reader in READERS]
    result = decision(*findings, period)
    return dict(result, readings=[r["status"] for r in findings], evidence=[pin({k: x for k, x in v.items() if k != "issuer"}) for v in findings])
