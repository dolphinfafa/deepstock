"""Two-issuer diagnostic for distributions by share and equity-instrument holder, in CNY thousands."""
from __future__ import annotations

from collections import defaultdict
import re
import unicodedata

from scripts.cn_prior_fields import TRANS, company
from scripts.cn_contemporary_covers import identify
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_statement_evidence import require

CODES = ("000063", "600188")
CURRENCY = re.compile(r"\u4eba\u6c11\u5e01\u5343\u5143|\u5343\u5143\u4eba\u6c11\u5e01|\u5355\u4f4d:\u5343\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01")
WRONG = re.compile(r"\u4e07\u5143|\u767e\u4e07\u5143|\u7f8e\u5143|\u6e2f\u5143|\u4eba\u6c11\u5e01\u5143|\u5907\u8003|\u6a21\u62df|\u6bcd\u516c\u53f8\u5229\u6da6\u8868")
GROUP = re.compile("\u5408\u5e76\u6570\u516c\u53f8\u6570\u5408\u5e76\u6570\u516c\u53f8\u6570")
INTEGERS = re.compile(r"(?<![\d,.])(?:\([0-9]{1,3}(?:,[0-9]{3})*\)|-?[0-9]{1,3}(?:,[0-9]{3})*)(?![\d,.%])")
PROFIT = re.compile(r"(?:[\u56db\u4e94\u516d]\u3001)?\u51c0\u5229\u6da6(?:/?\(?\u4e8f\u635f\)?)?(?:\(\u51c0\u4e8f\u635f\u4ee5.[-].\u53f7\u586b\u5217\))?$")
PARENT = re.compile(r"\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8(\u666e\u901a\u80a1\u80a1\u4e1c|\u6240\u6709\u8005|\u80a1\u4e1c)(?:\u7684\u51c0\u5229\u6da6)?(?:\(\u51c0\u4e8f\u635f\u4ee5.[-].\u53f7\u586b\u5217\))?:?$")
EQUITY = re.compile(r"\u5f52\u5c5e\u4e8e(\u6c38\u7eed\u7968\u636e|\u6bcd\u516c\u53f8\u5176\u4ed6\u6743\u76ca\u5de5\u5177)\u6301\u6709\u8005(?:\u7684\u5e94\u8ba1\u5229\u606f|\u7684\u51c0\u5229\u6da6)?(?:\(\u51c0\u4e8f\u635f\u4ee5.[-].\u53f7\u586b\u5217\))?$")
MINORITY = re.compile(r"\u5c11\u6570\u80a1\u4e1c\u635f\u76ca(?:\(\u51c0\u4e8f\u635f\u4ee5.[-].\u53f7\u586b\u5217\))?$")


def stable(value):
    return norm(value).translate(TRANS).replace("\u2014", "-").replace("\u2013", "-").replace("\u81f3", "-")


def layout(code, period, previous, page, index):
    """Headings can be stored after the table on one issuer's single-page statements."""
    year = int(period[:4])
    month = int(period[4:6])
    width = f"1-{month}\u6708"
    first, last = f"{year}\u5e74" + width, f"{year - 1}\u5e74" + width
    if code == "000063" and month in (3, 9):
        all_text = stable("".join(page))
        if (not GROUP.search(all_text) or first + last not in all_text or not CURRENCY.search(all_text)
                or "\u5229\u6da6\u8868" not in all_text or WRONG.search(all_text)):
            return
        return "group_company", (0, 2), 4
    nearby = stable("".join((previous + page[:index])[-160:]))
    at = nearby.rfind("\u5229\u6da6\u8868")
    if at < 2 or nearby[at-2:at] != "\u5408\u5e76" or re.search("\u73b0\u91d1\u6d41\u91cf\u8868|\u8d44\u4ea7\u8d1f\u503a\u8868|\u6743\u76ca\u53d8\u52a8\u8868", nearby[at:]):
        return
    head = nearby[at-2:at+200]
    if WRONG.search(head) or not CURRENCY.search(head):
        return
    if month == 12:
        if not (f"{year}\u5e74" in head and (f"{year-1}\u5e74" in head or "\u672c\u671f\u53d1\u751f\u989d\u4e0a\u671f\u53d1\u751f\u989d" in head)):
            return
        return "annual", (0, 1), 2
    if first not in head:
        return
    if month == 9:
        basic = "\u672c\u671f\u91d1\u989d(7-9\u6708)\u4e0a\u671f\u91d1\u989d(7-9\u6708)\u5e74\u521d-\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)\u4e0a\u5e74\u5e74\u521d-\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)"
        dated = f"{year}\u5e74\u7b2c\u4e09\u5b63\u5ea6(7-9\u6708){year-1}\u5e74\u7b2c\u4e09\u5b63\u5ea6(7-9\u6708){year}\u5e74\u524d\u4e09\u5b63\u5ea6(1-9\u6708){year-1}\u5e74\u524d\u4e09\u5b63\u5ea6(1-9\u6708)"
        if basic not in head and dated not in head:
            return
        return "quarter_and_ytd", (2, 3), 4
    caption = "\u7b2c\u4e00\u5b63\u5ea6" if month == 3 else "\u534a\u5e74\u5ea6"
    if (last in head or "\u672c\u671f\u53d1\u751f\u989d\u4e0a\u671f\u53d1\u751f\u989d" in head or "\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d" in head
            or f"{year}\u5e74{caption}{year-1}\u5e74{caption}" in head):
        return "group", (0, 1), 2


def literals(line):
    text = unicodedata.normalize("NFKC", line).translate(TRANS)
    # A repeated dash in both company columns is a placeholder and is never zero.
    minority = re.fullmatch(r"\s*\u5c11\u6570\u80a1\u4e1c\u635f\u76ca\s+(\(?-?[\d,]+\)?)\s+-\s+(\(?-?[\d,]+\)?)\s+-\s*", text)
    if minority and all(INTEGERS.fullmatch(word) for word in minority.groups()):
        text = "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca " + " ".join(minority.groups())
    hits = list(INTEGERS.finditer(text))
    values = []
    for match in hits:
        v = match[0].replace(",", "")
        if re.search(r"[+\-(]\s*$", text[:match.start()]) or re.match(r"^\s*[%)]", text[match.end():]):
            return [], ""
        values.append(-int(v[1:-1]) if v.startswith("(") else int(v))
    return values, stable(text[:hits[0].start()]) if hits else stable(text)


def label(lines, i, start):
    """Never cross an amount-bearing row. Exclude OCI and the company-only income statement."""
    original = start
    for n in range(5):
        if n:
            if i < n or literals(lines[i-n])[0]:
                break
            start = stable(lines[i-n]) + start
        if "\u7efc\u5408" in start or "\u6263\u9664" in start:
            break
        if hit := EQUITY.search(start):
            return "perpetual" if hit[1] == "\u6c38\u7eed\u7968\u636e" else "other_equity"
        if MINORITY.search(start):
            return "minority"
        if hit := PARENT.search(start):
            return {"\u666e\u901a\u80a1\u80a1\u4e1c": "ordinary", "\u6240\u6709\u8005": "owners", "\u80a1\u4e1c": "shareholders"}[hit[1]]
        if re.search(r"[\u56db\u4e94\u516d]\u3001\u51c0\u5229\u6da6(?:\(\u51c0\u4e8f\u635f\u4ee5.[-].\u53f7\u586b\u5217\)?)?$", start):
            return "net"
    if PROFIT.fullmatch(original):
        return "net"


def thousand(v):
    return amount(v * 100000)


def paired(table):
    def one(keys):
        rows = [v for k, v in table.items() if k in keys]
        return rows[0] if len(rows) == 1 else None

    base = one(("owners", "shareholders", "ordinary"))
    other = one(("other_equity", "perpetual"))
    minority, total = table.get("minority"), table.get("net")
    if not base:
        return
    roles = {}
    for n, role in enumerate(("current", "previous")):
        first = base[2][n]
        second = other[2][n] if other else None
        gross = first + second if second is not None else None
        components = [first] if gross is None else [first, second]
        matches = None
        if minority and total and (second is not None or not other):
            matches = sum(components) + minority[2][n] == total[2][n]
        roles[role] = dict(parent=thousand(first), other=thousand(second) if second is not None else None,
                           combined=thousand(gross) if gross is not None else None, balanced=matches)
    return roles


def annual_lines(lines):
    """A signed amount can occupy its own line in a two-column owner breakdown. Preserve line numbers."""
    out = list(lines)
    for i in range(len(lines) - 2):
        if (re.fullmatch(r"\(\u4e8c\)\u6309\u6240\u6709\u6743\u5f52\u5c5e\u5206\u7c7b1\.\u5c11\u6570\u80a1\u4e1c\u635f\u76ca-?[0-9]{1,3}(?:,[0-9]{3})*", stable(lines[i]))
                and INTEGERS.fullmatch(lines[i+1]) and stable(lines[i+2]).startswith("2.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6")):
            out[i] = lines[i] + " " + lines[i+1]
    return out


def scan(pages, code, period, *, annual_supplement=False):
    require(not annual_supplement or period.endswith("1231"), "Annual layout outside annual scope")
    by_role = defaultdict(list)
    for pg, raw in enumerate(pages, 1):
        lines = [s.strip() for s in raw.splitlines() if s.strip()]
        if annual_supplement:
            lines = annual_lines(lines)
        if not any(t in norm(raw) for t in ("\u51c0\u5229\u6da6", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8", "\u5176\u4ed6\u6743\u76ca\u5de5\u5177\u6301\u6709\u8005", "\u6c38\u7eed\u7968\u636e\u6301\u6709\u8005")):
            continue
        earlier = [q for x in pages[max(0, pg-3):pg-1] for q in x.splitlines() if q.strip()]
        for i, line in enumerate(lines):
            values, prefix = literals(line)
            missing = re.fullmatch(r"\s*\u5f52\u5c5e\u4e8e\u6c38\u7eed\u7968\u636e\u6301\u6709\u8005(?:\u7684\u5e94\u8ba1\u5229\u606f)?\s+([0-9,]+)(?:\s+([0-9,]+))?\s+-\s*(?:-\s*)?", line)
            if (not values or (len(values) < 2 and not missing)) or "%" in stable(line):
                continue
            if (prefix.endswith("\u5176\u4ed6\u6743\u76ca\u5de5\u5177\u6301\u6709\u8005\u7684\u51c0\u5229") and i == len(lines) - 1 and pg < len(pages)):
                tail = [stable(v) for v in pages[pg].splitlines() if v.strip()]
                if (len(tail) >= 4 and period[:4] + "\u5e74\u534a\u5e74\u5ea6\u62a5\u544a" == tail[0]
                        and tail[1] == f"{pg+1}/{len(pages)}" and tail[2] == "\u6da6"
                        and tail[3].startswith("\u516d\u3001\u5176\u4ed6\u7efc\u5408\u6536\u76ca")):
                    prefix += "\u6da6"
            kind = label(lines, i, prefix)
            if annual_supplement and prefix == "\u51c0(\u4e8f\u635f)/\u5229\u6da6":
                kind = "net"
            if not kind:
                continue
            spec = layout(code, period, earlier, lines, i)
            if not spec:
                continue
            role, columns, number = spec
            if len(values) != number:
                if (missing and kind == "perpetual" and len(values) == number // 2
                        and line.count("-") == number // 2 and len(columns) == 2):
                    values += [None] * (number // 2)
                elif role == "group_company" and kind == "minority" and len(values) == 2 and stable(line).endswith("-"):
                    columns = (0, 1)
                else:
                    continue
            prior = stable("".join(lines[:i])).split("\u5229\u6da6\u8868")[-1]
            if "\u5176\u4ed6\u7efc\u5408\u6536\u76ca" in prior or "\u5176\u4ed6\u7efc\u5408\u6536\u76ca" in stable(line):
                continue
            by_role[kind].append((pg, i+1, [values[c] for c in columns], role))
    entries = {k: [[p, i, [thousand(x) if x is not None else None for x in v], g] for p, i, v, g in rows] for k, rows in by_role.items()}
    combined = None
    occurrences = [r for items in by_role.values() for r in items]
    if (occurrences and all(len(v) == 1 for v in by_role.values()) and len({r[-1] for r in occurrences}) == 1
            and max(v[0] for v in occurrences) - min(v[0] for v in occurrences) <= 1):
        combined = paired({k: v[0] for k, v in by_role.items()})
    return dict(entries=entries, allocation=combined, identity=identify(pages, code, period) if pages else {})


def document(data, code, period, proof, *, annual_supplement=False):
    require(code in CODES and period[4:] in ("0331", "0630", "0930", "1231"), "Outside the scaled review")
    a, b = (scan(data["pages"][k], code, period, annual_supplement=annual_supplement)
            for k in ("pdfium", "pypdf"))
    complete = len(data["pages"]["pdfium"]) == len(data["pages"]["pypdf"]) > 0 and not any(data["issues"].values())
    identity, name = company(a["identity"], b["identity"])

    def traced(reader):
        return {k: [r[:1] + r[2:] for r in v] for k, v in reader["entries"].items()}

    common = complete and a["allocation"] == b["allocation"] and traced(a) == traced(b)
    return dict(code=code, period=period, proof=proof, digest=data["source"], identity=identity, name=name,
                pdfium=a, pypdf=b, complete=complete, common=a["allocation"] if common else None)


def page_chars(file, page_number=29, *, legacy=False):
    require(type(page_number) is int and page_number > 0, "Positive physical page number required")
    import pypdf
    import pypdfium2
    views = {"pypdf": [], "pdfium": []}

    def visitor(text, cm, tm, font, size):
        if text.strip():
            x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            views["pypdf"].append((round(x, 2), round(y, 2), norm(text)))

    with pypdf.PdfReader(str(file), strict=False) as source:
        if legacy:
            from scripts.cn_prior_text import expand_legacy_streams
            require(not source.is_encrypted and expand_legacy_streams(source), "No verified legacy streams")
        source.pages[page_number - 1].extract_text(visitor_text=visitor)
    with pypdfium2.PdfDocument(str(file)) as pdf:
        page = pdf[page_number - 1]
        content = page.get_textpage()
        for i in range(content.count_chars()):
            value = content.get_text_range(i, 1)
            if not value.strip():
                continue
            left, bottom, right, top = content.get_charbox(i, loose=True)
            views["pdfium"].append((round(left, 2), round((bottom + top) / 2, 2), norm(value)))
        content.close()
        page.close()
    return views


def axes(values):
    lines = []
    for x, y, text in sorted(values, key=lambda item: (-item[1], item[0])):
        if not lines or abs(y - lines[-1][0]) > 3.6:
            lines.append((y, []))
        lines[-1][1].append((x, text))
    return [(y, sorted(row)) for y, row in lines]


def geometry(points):
    """Use the headings for column locations. Never infer column order from the amounts."""
    lines = axes(points)
    labels = ["".join(t for _, t in line) for _, line in lines]
    title = "\u5408\u5e76\u6570\u516c\u53f8\u6570\u5408\u5e76\u6570\u516c\u53f8\u6570"
    require(labels.count(title) == 1 and "\u8d27\u5e01\u5355\u4f4d:\u4eba\u6c11\u5e01\u5343\u5143" in labels
            and "\u9879\u76ee2020\u5e741-9\u67082019\u5e741-9\u6708" in labels, "Unverified four-column header")
    at = labels.index(title)
    names = lines[at][1]
    starts, n = [], 0
    for x, text in names:
        if n % 3 == 0:
            starts.append(x)
        n += len(text)
    require(len(starts) == 4 and min(b - a for a, b in zip(starts, starts[1:])) >= 50,
            "Overlapping heading positions")
    spacing = (starts[-1] - starts[0]) / 3
    require(all(abs(b - a - spacing) < 0.12 * spacing for a, b in zip(starts, starts[1:])), "Uneven header")
    first = next(i for i in range(at + 1, len(lines)) if labels[i].startswith("\u56db\u3001\u51c0\u5229\u6da6"))
    end = next(i for i in range(first + 1, len(lines)) if labels[i].startswith("\u4e94\u3001\u5176\u4ed6\u7efc\u5408\u6536\u76ca"))
    rows = {}
    for i in range(first, end):
        cells = [""] * 5
        for x, s in lines[i][1]:
            cells[sum(x >= h - 0.36 * spacing for h in starts)] += s
        role = {"\u56db\u3001\u51c0\u5229\u6da6": "net", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u666e\u901a\u80a1\u80a1\u4e1c": "ordinary",
                "\u5f52\u5c5e\u4e8e\u6c38\u7eed\u7968\u636e\u6301\u6709\u8005": "perpetual", "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca": "minority"}.get(cells[0])
        if role:
            require(role not in rows and all(INTEGERS.fullmatch(c) or (role == "minority" and j % 2 and c == "-")
                                            for j, c in enumerate(cells[1:])), "Unclear equity allocation table")
            rows[role] = (29, i + 1, [literals(cells[j])[0][0] for j in (1, 3)], "geometric")
    require(list(rows) == ["net", "ordinary", "perpetual", "minority"], "Different earnings row order")
    return dict(columns=starts, rows={k: v[1] for k, v in rows.items()}, allocation=paired(rows),
                points=pin(points))


def extra_page(file, reading):
    from deepstock.data.store import digest
    require(reading["common"] is None and reading["complete"] and reading["identity"] == "direct"
            and (reading["code"], reading["period"]) == ("000063", "20200930")
            and file.name.lower() == "1208637839.pdf" and digest(file) == reading["digest"], "Different page case")
    reports = {k: geometry(v) for k, v in page_chars(file).items()}
    result = reports["pypdf"]["allocation"]
    require(result and result == reports["pdfium"]["allocation"] and all(t["balanced"] for t in result.values())
            and digest(file) == reading["digest"], "Different geometry readings or inconsistent distribution")
    return reports
