"""Verify current parent income at the displayed statement precision on the 14 coarse C1 summaries."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from scripts.report_cn_later_releases import read_original, stores
from scripts.report_cn_original_supplement import BANK, FOLDER, READINGS, SAFETY, VERSIONS, amount, selected
from scripts.report_cn_original_witnesses import DEFAULT, SUPPORT, load, persist, pin, require
from scripts.report_cn_other_leads import compact, plain, period_head

PAGES = {
    "60922185": (15, 16),
    "60931370": (12, 12),
    "61442409": (102, 103),
    "61512550": (36, 36),
    "61732073": (14, 15),
    "61740694": (17, 18),
    "62296025": (98, 98),
    "62296708": (139, 140),
    "62437501": (18, 18),
    "62439731": (13, 13),
    "62954289": (94, 95),
    "63030816": (52, 52),
    "63214051": (15, 16),
    "63219144": (14, 15),
}
WHOLE = r"(?:[1-9]\d{0,2}(?:,\d{3})+|0|[1-9]\d*)"
UNIT = re.compile(r"-?" + WHOLE + r"|\(\s*" + WHOLE + r"\s*\)|-")
RAIL = "\u4e2d\u56fd\u94c1\u5efa\u80a1\u4efd\u6709\u9650\u516c\u53f8"
SPECIAL = "61512550"


def field(text):
    """Keep a printed dash missing and an accounting loss negative."""
    require(UNIT.fullmatch(text), "Unverified integer or parenthesis")
    if text == "-":
        return None
    raw = text.replace(",", "")
    return -int(raw[1:-1]) if raw.startswith("(") else int(raw)


def read_row(pages, label, width):
    results = []
    for page in pages:
        rows = [plain(t.strip()) for t in page.splitlines() if t.strip()]
        for j, line in enumerate(rows):
            if not compact(line).startswith(label[:3]):
                continue
            content = ""
            for x in rows[j:j+4]:
                content += x
                if not compact(content).startswith(label):
                    continue
                size = len(label)
                i = 0
                while size and i < len(content):
                    if not content[i].isspace():
                        size -= 1
                    i += 1
                rest = content[i:].strip()
                if not rest:
                    continue
                if rest[0] not in "-(0123456789":
                    break
                found, offset = [], 0
                for m in UNIT.finditer(rest):
                    gap = rest[offset:m.start()]
                    require(not gap.strip() and (not found or bool(gap)), "Unseparated scaled cells")
                    found.append(field(m[0]))
                    offset = m.end()
                require(rest[offset:].strip() == "" and len(found) == width, "Incorrect monetary width")
                results.append(found)
                break
    require(len(results) == 1, "Statement row missing or ambiguous")
    return results[0]


def headers(pages, tag, code, end):
    start, finish = PAGES[tag]
    page = compact(pages[start-1])
    year, md = end[:4], end[4:]
    order = year + "\u5e74" + str(int(year)-1) + "\u5e74"
    if code == "600036":
        title = "\u5408\u5e76\u5229\u6da6\u8868"
        units = "\u8d27\u5e01\u5355\u4f4d\u5747\u4ee5\u4eba\u6c11\u5e01\u767e\u4e07\u5143\u5217\u793a"
        label = {"0331": "\u622a\u81f33\u670831\u65e5\u6b621-3\u6708\u671f\u95f4", "0630": "\u622a\u81f36\u670830\u65e5\u6b626\u4e2a\u6708\u671f\u95f4",
                 "0930": "\u622a\u81f39\u670830\u65e5\u6b62\u622a\u81f39\u670830\u65e5\u6b621-9\u6708\u671f\u95f47-9\u6708\u671f\u95f4",
                 "1231": "\u622a\u81f3\u4e8c\u96f6\u4e00\u4e8c\u5e74\u5341\u4e8c\u6708\u4e09\u5341\u4e00\u65e5\u6b62\u5e74\u5ea6"}[md]
        if md == "1231":
            period_head(page, [title, label, units, order])
        else:
            period_head(page, [title, units, label, order * (2 if md == "0930" else 1)])
        require("\u62db\u5546\u94f6\u884c" in page and "\u6bcd\u516c\u53f8\u5229\u6da6\u8868" not in page, "Wrong bank or statement")
        if start < finish:
            period_head(compact(pages[finish-1]), ["\u5408\u5e76\u5229\u6da6\u8868(\u7eed)", units, BANK])
        return "net", BANK, "\u5f52\u5c5e\u4e8e\u5c11\u6570\u80a1\u4e1c\u7684\u51c0\u5229\u6da6" if tag == "60931370" else "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca", 0, 100_000_000
    require(code == "601186", "Unknown scale")
    caption = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
    if tag == SPECIAL:
        period_head(compact(pages[31]), [RAIL, "\u5df2\u5ba1\u9605\u8d22\u52a1\u62a5\u8868", "1.\u5408\u5e76\u8d44\u4ea7\u8d1f\u503a\u88682-3", "2.\u5408\u5e76\u5229\u6da6\u88684",
                                        "3.\u5408\u5e76\u80a1\u4e1c\u6743\u76ca\u53d8\u52a8\u88685-6"])
        period_head(compact(pages[49]), ["\u8bb0\u8d26\u672c\u4f4d\u5e01\u548c\u7f16\u5236\u672c\u8d22\u52a1\u62a5\u8868\u6240\u91c7\u7528\u7684\u8d27\u5e01\u5747\u4e3a\u4eba\u6c11\u5e01",
                                        "\u9664\u6709\u7279\u522b\u8bf4\u660e\u5916,\u5747\u4ee5\u4eba\u6c11\u5e01\u5343\u5143\u4e3a\u5355\u4f4d\u8868\u793a"])
        period_head(page, ["\u9644\u6ce8\u4e94", "\u622a\u81f32012\u5e746\u670830\u65e5\u6b626\u4e2a\u6708\u671f\u95f4", "\u622a\u81f32011\u5e746\u670830\u65e5\u6b626\u4e2a\u6708\u671f\u95f4", "\u8425\u4e1a\u6536\u5165",
                           "\u5229\u6da6\u603b\u989d", caption, "\u5c11\u6570\u80a1\u4e1c\u6536\u76ca/(\u635f\u5931)", "\u6bcf\u80a1\u6536\u76ca"])
        require("\u5355\u4f4d:" not in page and end == "20120630", "Unexpected exception to group unit")
        return "net", caption, "\u5c11\u6570\u80a1\u4e1c\u6536\u76ca/(\u635f\u5931)", 0, 100_000
    if md in ("0630", "1231"):
        head = [RAIL, "\u5408\u5e76\u5229\u6da6\u8868"]
        if md == "0630":
            head.extend(["\u622a\u81f32013\u5e746\u670830\u65e5\u6b626\u4e2a\u6708\u671f\u95f4", "\u91d1\u989d\u5355\u4f4d\u4e3a\u4eba\u6c11\u5e01\u5343\u5143", "\u9644\u6ce8\u4e94",
                         "\u622a\u81f32013\u5e746\u670830\u65e5\u6b626\u4e2a\u6708\u671f\u95f4", "\u622a\u81f32012\u5e746\u670830\u65e5\u6b626\u4e2a\u6708\u671f\u95f4"])
        else:
            head.extend(["2012\u5e74\u5ea6", "\u91d1\u989d\u5355\u4f4d\u4e3a\u4eba\u6c11\u5e01\u5343\u5143", "\u9644\u6ce8\u4e94", order])
        period_head(page, head)
        return "net", caption, "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca", 0, 100_000
    head = ["\u5408\u5e76\u5229\u6da6\u8868"]
    if md == "0331":
        head.append(year + "\u5e741-3\u6708")
        duration = "\u672c\u671f\u91d1\u989d(1-3\u6708\u4efd)\u4e0a\u5e74\u540c\u671f\u91d1\u989d"
    elif year == "2012":
        duration = "2012\u5e741\u6708-9\u67082011\u5e741\u6708-9\u67082012\u5e747\u6708-9\u67082011\u5e747\u6708-9\u6708"
    else:
        duration = "\u672c\u671f\u91d1\u989d(7-9\u6708)\u4e0a\u671f\u91d1\u989d(7-9\u6708)\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)\u4e0a\u5e74\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)"
    period_head(page, [*head, "\u7f16\u5236\u5355\u4f4d:" + RAIL, "\u5355\u4f4d:\u5343\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01", "\u9879\u76ee", duration, "\u4e00\u3001\u8425\u4e1a\u603b\u6536\u5165"])
    return "numbered", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6", "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca", 2 if tag == "63219144" else 0, 100_000


def allocation(net, parent, minority):
    require(all(v is not None for v in net + parent), "Missing net or ownership value")
    for a, b, c in zip(net, parent, minority, strict=True):
        require(a == b if c is None else a == b + c, "Imbalanced printed allocation")


def statement(pages, tag, code, period):
    style, caption, share, pos, step = headers(pages, tag, code, period)
    width = 4 if period.endswith("0930") else 2
    first, final = PAGES[tag]
    section = pages[first-1:final]
    label = "\u4e94\u3001\u51c0\u5229\u6da6(\u51c0\u4e8f\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)" if style == "numbered" else "\u51c0\u5229\u6da6"
    net, parent, minority = [read_row(section, c, width) for c in (label, caption, share)]
    allocation(net, parent, minority)
    return dict(start=first, end=final, step=step, column=pos, width=width, missing=minority.count(None),
                proof=pin([net, parent, minority]), via_notes=tag == SPECIAL), parent[pos] * step


def rounded(value, step):
    require(type(value) is int and type(step) is int and step > 0, "Missing scaled amount")
    return (-1 if value < 0 else 1) * ((2 * abs(value) + step) // (2 * step)) * step


def checks(base, host):
    q = selected(base, host)
    prior = load(base / FOLDER / "additional", SUPPORT[host])
    require(prior["host"] == host and prior["inputs"] == READINGS[host] and prior["readers"] == VERSIONS,
            "Wrong summary receipt")
    roots = stores(base)
    result = {}
    for k, row in prior["records"].items():
        if not row["step"] or row["step"] == 1:
            continue
        (code, p, day, sha), v = q[k]
        tag = Path(k).stem
        require(tag in PAGES and sha == row["source"] and day == row["day"] and row["receipt"] == pin(v),
                "Different document or supplier information in source")
        data, fingerprint = read_original(base, roots, k, sha)
        require(fingerprint == v["text"], "Different native text")
        a, b = [statement(data["pages"][reader], tag, code, p) for reader in ("pdfium", "pypdf")]
        require(a == b, "Different consolidated statements")
        allocation_, value = a
        require(allocation_["step"] <= row["step"] and amount(rounded(value, row["step"])) == row["printed"],
                "Statement and summary disagree at printed precision")
        result[k] = dict(receipt=pin(row), code=code, period=p, day=day, shown=amount(value),
                         summary=row["printed"], unit=row["step"], **allocation_)
    return result


def report(base, host, *, save=False):
    records = checks(base, host)
    output = dict(host=host, source=SUPPORT[host], records=records, **SAFETY)
    if save:
        persist(base / FOLDER / "displays", output)
    return dict(proof=pin(output), reports=len(records), steps=Counter(str(v["step"]) for v in records.values()),
                finer=sum(v["step"] < v["unit"] for v in records.values()),
                columns=sum(v["width"] for v in records.values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=sorted(READINGS))
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
