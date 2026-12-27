"""Read a fixed set of ownership rows by their physical location and printed intervals, before comparison."""
from __future__ import annotations

import re
import subprocess

from scripts.cn_issuer_coordinates import PARENT, SHARE, geometry, label_run, money_cell
from scripts.cn_prior_annual_fields import signed
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_display_statements import rounded
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_interim_pages import physical
from scripts.report_cn_statement_evidence import require

PAGES = {
    "58543744": (8, 9),
    "58587600": (8, 8),
    "59296467": (10, 10),
    "59826787": (28, 29),
    "59845426": (26, 26),
    "59910940": (26, 26),
    "60085702": (8, 9),
    "60112136": (11, 11),
    "60120897": (8, 8),
    "60913307": (11, 11),
    "60921232": (10, 11),
    "61328620": (28, 29),
    "61428303": (30, 30),
    "62345174": (53, 53),
    "1200730166": (17, 19),
    "1201745563": (14, 15),
    "1202802324": (13, 15),
    "1206166064": (15, 16),
    "1206319433": (16, 17),
    "1207039336": (20, 21),
    "1207384063": (20, 21),
}
HORIZONTAL = {"000155", "000511", "002240", "600111"}
MIXED = "600318"
NUM = re.compile(r"(?<![0-9,.])-?(?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|[0-9]+)\.[0-9]{2}(?![\d.,])")
BLANKS = {"59296467": 2, "60921232": 3, "59845426": 2, "59910940": 2}
DATES = {"000155": ("0331", "0630", "0930"), "600111": ("0930",), "000511": ("0930",),
         "002240": ("0630",), "002132": ("0930",), "600318": ("0930",), "600425": ("1231",),
         "002781": ("0930",), "002247": ("0331",), "600054": ("0331",)}
ORIGINAL = ("58543744", "60085702", "62345174")


def compact(text):
    return norm(text).translate(str.maketrans({"\u2014": "-", "\u2013": "-", "~": "-", "\u81f3": "-", "\uff0d": "-"}))


def body(file, first, last):
    require(1 <= first <= last <= first+2, "Unregistered width")
    raw = subprocess.run(["pdftotext", "-layout", "-f", str(first), "-l", str(last), str(file), "-"],
                         capture_output=True, timeout=90, check=True).stdout
    group = physical(raw.decode("utf-8").split("\f"))
    require(len(group) == last-first+1, "Missing physical extraction")
    return group


def interval(first, code, period):
    """Identify the actual cumulative column. Repeated current and prior headings have different ownership axes."""
    year, end = period[:4], period[4:]
    require(end in DATES[code], "Unexpected period")
    s = compact(first)
    months = {"0331": "3", "0630": "6", "0930": "9", "1231": "12"}
    target = year + r"\u5e741\u6708?-" + months[end] + "\u6708"
    direct = bool(re.search(target, s))
    if code == "000155" and end == "0630":
        s = s.replace("\u5229\u5229\u6da6\u6da6\u8868\u8868", "\u5229\u6da6\u8868")
    if code == "600054" and period == "20120331":
        s = s.replace("\u672c\u671f\u91d1\u989d(2012\u5e741-3\u6708)\u4e0a\u671f\u91d1\u989d", "\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d")
    unit = re.search(r"(?:\u91d1\u989d)?\u5355\u4f4d:\(?(?:\u4eba\u6c11\u5e01)?\)?\u5143|\u91d1\u989d\u5355\u4f4d\u5747\u4e3a\u4eba\u6c11\u5e01\u5143", s)
    require(unit and not re.search("\u5355\u4f4d:(?:\u4eba\u6c11\u5e01)?(?:\u5343|\u4e07|\u767e\u4e07|\u4ebf)\u5143", s), "No unique yuan unit")
    if code in HORIZONTAL:
        require("\u5229\u6da6\u8868" in s or "\u5229\u6da6\u53ca\u5229\u6da6\u5206\u914d\u8868" in s, "Missing statement")
        if code == "600111":
            require(direct and "\u5408\u5e76\u6570\u6bcd\u516c\u53f8\u6570\u9879\u76ee\u672c\u62a5\u544a\u671f\u6570\u4e0a\u5e74\u540c\u671f\u6570\u672c\u62a5\u544a\u671f\u6570\u4e0a\u5e74\u540c\u671f\u6570" in s,
                    "Unexpected period and ownership orientation")
        elif code == "000511":
            require(direct and "\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868" in s and "\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d\u9879\u76ee\u5408\u5e76\u6bcd\u516c\u53f8\u5408\u5e76\u6bcd\u516c\u53f8" in s,
                    "Missing year to date consolidated column")
        elif end == "0630" and code == "000155":
            require((direct or year + "\u5e74\u534a\u5e74\u5ea6\u62a5\u544a" in s)
                    and "\u672c\u671f\u6570\u4e0a\u5e74\u540c\u671f\u6570\u9879\u76ee\u9644\u6ce8\u5408\u5e76\u6570\u6bcd\u516c\u53f8\u5408\u5e76\u6570\u6bcd\u516c\u53f8" in s,
                    "Missing first-half period or ownership")
        else:
            require(direct and "\u9879\u76ee\u5408\u5e76\u6bcd\u516c\u53f8\u5408\u5e76\u6bcd\u516c\u53f8" in s, "Missing current consolidated column")
            if code == "000155":
                previous = str(int(year)-1) + r"\u5e741\u6708?-" + months[end] + "\u6708"
                require(re.search(target+previous+"\u9879\u76ee", s), "Unverified direction")
            else:
                require("\u672c\u671f\u4e0a\u5e74\u540c\u671f\u9879\u76ee" in s, "No comparative period header")
        return 0
    if code == MIXED:
        require(direct and "\u5408\u5e76\u5229\u6da6\u8868" in s and "\u672c\u671f\u91d1\u989d(7-9\u6708)\u4e0a\u671f\u91d1\u989d(7-9\u6708)" in s
                and "\u5e74\u521d-\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)\u4e0a\u5e74\u5e74\u521d-\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)" in s,
                "No distinct quarter and cumulative headings")
        return 2
    if end == "0930":
        require("\u5408\u5e76\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868" in s and re.search("\u9879\u76ee\u672c\u671f(\u91d1\u989d|\u53d1\u751f\u989d)\u4e0a\u671f(\u91d1\u989d|\u53d1\u751f\u989d)", s),
                "Missing consolidated year to date report")
    else:
        require("\u5408\u5e76\u5229\u6da6\u8868" in s and re.search("\u672c\u671f(\u91d1\u989d|\u53d1\u751f\u989d)\u4e0a\u671f(\u91d1\u989d|\u53d1\u751f\u989d)", s)
                and (end != "1231" or year + "\u5e74\u5ea6" in s), "Unverified consolidated heading")
    return 0


def parent_line(page, stem, width, column):
    lines = page.splitlines()
    hits = []
    for i, line in enumerate(lines):
        if "\u5f52\u5c5e" not in norm(line):
            continue
        for j in range(i, min(i+4, len(lines))):
            cells = signed(lines[j])
            if not cells:
                continue
            if stem == "1201745563" and re.fullmatch(r"\s*\d,\d\s+\d\d,\d{3}\.\d{2}\s+.+", lines[j]):
                # An unrelated first quarter column has an interrupted token. Never reconstruct that token.
                # Only read the distinct, intact current YTD cell at the third physical column.
                parts = lines[j].split()
                require(len(cells) == 4 and column == 2 and len(parts) == 5 and all(NUM.fullmatch(v) for v in parts[2:])
                        and norm("".join(lines[i:j])) == PARENT and signed(parts[3]) == [cells[2]],
                        "Unexpected split in a cumulative field")
                hits.append(dict(lines=[i+1, j+1], digest=pin(lines[i:j+1]),
                                 cells=[None, *[amount(v) for v in cells[1:]]]))
                break
            first = NUM.search(lines[j])
            if not first:
                break
            label = norm("".join(lines[i:j]) + lines[j][:first.start()])
            if label not in {PARENT, "(\u4e00)"+PARENT, "1."+PARENT, "1\u3001"+PARENT}:
                break
            if len(cells) < width and stem == "1200730166" and j+1 < len(lines):
                if not lines[j+1].strip() and j+2 < len(lines):
                    j += 1
                next_line = lines[j+1].strip()
                if NUM.fullmatch(next_line):
                    cells.extend(signed(next_line))
                    j += 1
            require(len(cells) == width and column < width, "Unexpected ownership row size")
            hits.append(dict(lines=[i+1, j+1], digest=pin(lines[i:j+1]), cells=[amount(v) for v in cells]))
            break
    require(len(hits) == 1, "Missing or repeated ownership row")
    return hits[0]


def coordinates(file, number, stem, value):
    words = geometry(file, number, number)[number]
    rows = []
    for w in words:
        seq = label_run(words, w)
        if not seq or "".join(t.value for t in seq) != PARENT:
            continue
        cells = sorted((z for z in words if z.x > w.right-2 and w.y-8 < z.y < seq[-1].y+9
                        and money_cell([z]) is not None), key=lambda z: z.x)
        require(len(cells) == BLANKS.get(stem, 4), "Unexpected populated columns")
        first = 310 if stem in ("59845426", "59910940") else 270
        require(cells[0].right <= first and cells[1].right > first + 70 and amount(money_cell(cells[:1])) == value,
                "Wrong leftmost consolidated amount")
        rows.append([w.box(), [z.box() for z in cells]])
    require(len(rows) == 1, "No unambiguous ownership location")
    return rows[0]


def upright(file, number, stem, digest):
    target = {"1201745563": (384.31, 577.44), "1200730166": (316.96, 208.55)}[stem]
    words = geometry(file, number, number)[number]
    matched = [w for w in words if tuple(w.box()[:2]) == target]
    require(len(matched) == 1 and money_cell(matched) is not None and amount(money_cell(matched)) == digest,
            "Unverified printed cumulative cell")
    return matched[0].box()


def cell(file, data, code, period):
    k = file.stem
    first, last = PAGES[k]
    engines = ("pdfium", "pypdf")
    reports = {name: data["pages"][name][first-1:last] for name in engines}
    if k in ORIGINAL:
        reports.pop("pypdf")
        reports["layout"] = body(file, first, last)
    records = {}
    for name, seq in reports.items():
        require(len(seq) == last-first+1, "Missing pages")
        head = seq[0]
        if first == last:
            head = head[:head.find("\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6")] if "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6" in head else head
        index = interval(head, code, period)
        width = BLANKS.get(k, 4 if code in HORIZONTAL or code == MIXED else 2)
        row = parent_line(seq[-1], k, width, index)
        records[name] = dict(row, column=index, heading=pin(head))
    a, b = records.values()
    require(a["column"] == b["column"] and a["cells"] == b["cells"], "Readers differ on the ownership row")
    value = a["cells"][a["column"]]
    boxes = coordinates(file, last, k, value) if k in BLANKS else []
    if k in {"1201745563", "1200730166"}:
        boxes = upright(file, last, k, value)
    return dict(views=records, location=[first, last], column=a["column"], token=value, boxes=boxes)


def footer(file, data, row, observation):
    """The table below the summary has another unit. Use physical order and compare at CNY 100 only."""
    words = geometry(file, 7, 7)[7]
    units = [v for v in words if v.value in ("\u5355\u4f4d:\u4e07\u5143", "\u5355\u4f4d:\u5143")]
    require([(v.value, v.box()[:2]) for v in units] == [("\u5355\u4f4d:\u4e07\u5143", [401.28, 353.55]),
                                                         ("\u5355\u4f4d:\u5143", [411.72, 560.19])],
            "Changed summary or adjacent unit")
    labels = [seq for w in words if (seq := label_run(words, w)) and "".join(v.value for v in seq) == SHARE]
    require(len(labels) == 1 and labels[0][0].box()[:2] == [95.04, 200.31], "Wrong annual amount row")
    first = [w for w in words if w.box()[:2] == [262.44, 208.77]]
    require(len(first) == 1 and money_cell(first) is not None and labels[0][0].y < first[0].y < units[0].y
            and any(w.value == "2012" and w.x < first[0].x < w.right and 160 < w.y < 165 for w in words)
            and any(w.value == "2011" and w.x > first[0].right and 160 < w.y < 165 for w in words),
            "Different summary period")
    value = money_cell(first)
    raw = data["pages"]["pdfium"]
    records = raw[52].splitlines()
    net, owners, minority = [signed(records[i]) for i in (36, 38, 39)]
    require(len(net) == len(owners) == len(minority) == 2 and
            all(t == a+b for t, a, b in zip(net, owners, minority, strict=True))
            and amount(owners[0]) == row["token"] == observation["original"]["value"]
            and observation["original"]["basis"] == "summary_rounded" and observation["opposing"]
            and amount(value) == observation["views"][0][0]["printed"] and rounded(owners[0], 10000) == value*10000,
            "Rounded summary or original consolidated cell not verified")
    return dict(summary=first[0].box(), units=[w.box() for w in units], pages=[7, 53],
                step_fen=10000, total_balanced=True, summary_rounded=True, basis="statement")


def conflict(data, row):
    """Both summary positions are for Q1. Preserve the CNY 20 discrepancy with the consolidated row."""
    readings = []
    for name in ("pdfium", "pypdf"):
        pages = data["pages"][name]
        found = [s for s in pages[2].splitlines() if norm(s).startswith(SHARE+"(\u5143)")]
        consolidated = [s for s in pages[10].splitlines() if norm(s).startswith(PARENT)]
        require(len(found) == len(consolidated) == 1
                and "\u672c\u62a5\u544a\u671f(1-3\u6708)\u5e74\u521d-\u62a5\u544a\u671f\u671f\u672b" in compact(pages[2]), "Invalid first quarter headings")
        first, second = signed(found[0]), signed(consolidated[0])
        require(len(first) == len(second) == 2 and first[0] == first[1] and amount(second[0]) == row["token"]
                and abs(first[0]-second[0]) == 2000 and first[0]*second[0] > 0, "Original dispute did not reproduce")
        readings.append([amount(first[0]), amount(second[0])])
    require(readings[0] == readings[1], "Changed reader disagreement")
    return dict(summary=readings[0][0], statement=readings[0][1], pages=[3, 11], competing=True, same_sign=True)
