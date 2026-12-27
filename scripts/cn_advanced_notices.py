"""Limited, separate public checks for the registered C1 advance notices and printed units."""
from __future__ import annotations

from scripts.capture_cn_advanced_documents import NOTES
from scripts.cn_prior_fields import amounts, document as interim
from scripts.cn_prior_scaled import CODES, document as scaled
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_correction_evidence import amount, pin, values
from scripts.report_cn_statement_evidence import require

COMPARATIVE = "1204788226"
ALLOCATION = {"1203313044", "1204480445", "1204826927"}
PARENT = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"


def insist(text, *expected):
    require(all(part in norm(text) for part in expected), "Missing dated disclosure headings")


def paired_line(page, first, second="", *, start=0, end=None):
    """Use a unique full parent concept and the printed value row, before any comparison."""
    rows = page.splitlines()
    hits = []
    for i in range(start, min(len(rows), end or len(rows))):
        if second:
            if not i or norm(rows[i - 1]) != first or not norm(rows[i]).startswith(second):
                continue
        elif not norm(rows[i]).startswith(first):
            continue
        values = amounts(rows[i])
        require(len(values) == 2, "Unconfirmed signed pair")
        hits.append((i + 1, values))
    require(len(hits) == 1, "No unique parent row")
    return hits[0]


def allocation(data, code, period, proof):
    require(code in CODES, "Unknown distribution schedule")
    review = scaled(data, code, period, proof, annual_supplement=period.endswith("1231"))
    require(review["complete"] and review["identity"] in ("direct", "name_only") and review["common"]
            and all(v["balanced"] for v in review["common"].values()), "Unreconciled printed precision")
    references = {}
    for key in ("pdfium", "pypdf"):
        parts = review[key]["entries"]
        require(set(parts) == {"ordinary", "perpetual", "minority", "net"}, "Different holder definitions")
        references[key] = {row: [v[:2] for v in cells] for row, cells in parts.items()}
    return dict(topic="thousand_yuan", identity=review["identity"], verification=pin(review),
                scaled=review["common"], references=references, signed=[])


def placement(key, pages):
    """The original printed unit and period must be identifiable on the specific pages."""
    first = pages[0]
    if key == "59790400":
        insist(first, "601901", "\u65b9\u6b63\u8bc1\u5238\u80a1\u4efd\u6709\u9650\u516c\u53f8", "\u4e0a\u5e02\u516c\u544a\u4e66")
        page = pages[12]
        insist(page, "2011\u5e741-6\u6708\u8d22\u52a1\u6570\u636e", "\u672a\u7ecf\u5ba1\u8ba1", "\u516c\u53f8\u4e0a\u5e02\u540e\u4e0d\u518d\u62ab\u97322011\u5e74\u534a\u5e74\u62a5",
               "\u9879\u76ee2011\u5e741-6\u67082010\u5e741-6\u6708", "\u5229\u6da6\u603b\u989d(\u5143)", "\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca\u540e\u7684\u51c0\u5229\u6da6")
        number, pair = paired_line(page, "\u5f52\u5c5e\u4e8e\u53d1\u884c\u4eba\u80a1\u4e1c\u7684\u51c0\u5229\u6da6", "(\u5143)")
        return [[13, number]], pair
    require(key == "1203017880", "Unexpected offering")
    insist(first, "\u9ad8\u65af\u8d1d\u5c14\u6570\u7801\u79d1\u6280\u80a1\u4efd\u6709\u9650\u516c\u53f8", "\u62db\u80a1\u610f\u5411\u4e66")
    header = "\u5408\u5e76\u5229\u6da6\u8868\u4e3b\u8981\u6570\u636e\u5355\u4f4d:\u5143\u9879\u76ee2016\u5e741-9\u67082015\u5e741-9\u6708"
    insist(pages[23], "\u76f8\u5173\u8d22\u52a1\u4fe1\u606f\u672a\u7ecf\u5ba1\u8ba1,\u4f46\u5df2\u7ecf\u4f1a\u8ba1\u5e08\u5ba1\u9605", header)
    insist(pages[334], header)
    insist(pages[335], "\u9879\u76ee2016\u5e741-9\u67082015\u5e741-9\u6708")
    a, pair = paired_line(pages[23], PARENT)
    b, repeat = paired_line(pages[335], PARENT, end=7)
    require(pair == repeat, "Inconsistent placement figures")
    return [[24, a], [336, b]], pair


def correction(key, pages):
    first = pages[0]
    code = NOTES[key][0]
    insist(first, code)
    if key == "1204154065":
        insist(first, "\u524d\u671f\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63")
        insist(pages[1], "\u8ffd\u6eaf\u8c03\u65742016\u5e74\u5ea6\u4e3b\u8425\u4e1a\u52a1\u6536\u5165\u3001\u4e3b\u8425\u4e1a\u52a1\u6210\u672c", "\u5229\u6da6\u603b\u989d\u3001\u51c0\u5229\u6da6\u5747\u65e0\u5f71\u54cd", "\u5408\u5e76\u5229\u6da6\u8868")
        return [1, 2], "revenue_and_cost", []
    if key == "1206457842":
        insist(first, "2019\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a", "\u66f4\u6b63\u540e:\u5408\u5e76\u5229\u6da6\u8868:\u672c\u671f\u53d1\u751f\u989d", "\u8d22\u52a1\u8d39\u7528", "\u5229\u606f\u8d39\u7528", "\u5229\u606f\u6536\u5165",
               "\u9664\u4e0a\u8ff0\u66f4\u6b63\u7684\u5185\u5bb9\u5916,\u539f\u516c\u544a\u5176\u4ed6\u5185\u5bb9\u4e0d\u53d8")
        return [1], "finance_expenses", []
    if key == "59242907":
        insist(first, "2010\u5e74\u5e74\u5ea6\u62a5\u544a\u53ca\u5176\u6458\u8981", "\u80a1\u4e1c\u6570\u91cf\u548c\u6301\u80a1\u60c5\u51b5", "\u91cd\u5927\u8bc9\u8bbc\u4ef2\u88c1\u4e8b\u9879", "\u6301\u80a1\u6bd4\u4f8b\u62ab\u9732")
        require("\u51c0\u5229\u6da6" not in norm(first), "Different correction subject")
        return [1], "holdings_and_litigation", []
    require(key == "1201924525", "Unknown correction")
    insist(first, "2015\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u66f4\u6b63\u516c\u544a", "\u9879\u76ee\u66f4\u6b63\u524d\u66f4\u6b63\u540e")
    insist(pages[2], "\u5408\u5e76\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868")
    insist(pages[3], "\u6bcd\u516c\u53f8\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868")
    line, pair = paired_line(pages[3], PARENT[:-2], PARENT[-2:], end=6)
    require(pair[0] != pair[1] and line < 7, "Unverified correction columns")
    # The correction has no independent currency heading. Test the pair only against both original tables.
    return [1, 3, 4], "before_after_unscaled", [[4, line, *pair]]


def numbers(page, concept, expected):
    rows = [(index, line) for index, line in enumerate(page.splitlines(), 1) if norm(line).startswith(concept)]
    require(len(rows) == 1, "No unique signed adjustment row")
    line_number, line = rows[0]
    parsed = list(values(line))
    require(len(parsed) == expected and amounts(line) == [amount(v) for v in parsed], "Incomplete correction row")
    return line_number, parsed


def paired_interims(key, pages):
    """Check the two interims against their single third quarter. All three are dated to the correction."""
    insist(pages[0], "\u5e7f\u4e1c\u7fa4\u5174\u73a9\u5177\u80a1\u4efd\u6709\u9650\u516c\u53f8", "\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63")
    matrix, rows = [], []
    notice = key == "1207951249"
    if notice:
        insist(pages[0], "002575")
        page_ids = [3, 6, 7]
        labels = ["2019\u5e74\u534a\u5e74\u5ea6\u5408\u5e76\u5229\u6da6\u8868", "2019\u5e74\u4e09\u5b63\u5ea6\u5408\u5e76\u672c\u62a5\u544a\u671f\u5229\u6da6\u8868", "2019\u5e74\u4e09\u5b63\u5ea6\u5408\u5e76\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868"]
    else:
        insist(pages[1], "\u66f4\u6b63\u540e\u76842019\u5e74\u534a\u5e74\u5ea6\u8d22\u52a1\u62a5\u8868")
        insist(pages[29], "\u66f4\u6b63\u540e\u76842019\u5e74\u4e09\u5b63\u5ea6\u8d22\u52a1\u62a5\u8868", "2019\u5e749\u670830\u65e5")
        page_ids = [9, 37, 42]
        labels = ["\u5408\u5e76\u5229\u6da6\u8868\u5355\u4f4d:\u5143\u9879\u76ee2019\u5e74\u534a\u5e74\u5ea62018\u5e74\u534a\u5e74\u5ea6", "\u5408\u5e76\u672c\u62a5\u544a\u671f\u5229\u6da6\u8868\u5355\u4f4d:\u5143\u9879\u76ee\u672c\u671f\u53d1\u751f\u989d\u4e0a\u671f\u53d1\u751f\u989d",
                  "\u5408\u5e76\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868\u5355\u4f4d:\u5143\u9879\u76ee\u672c\u671f\u53d1\u751f\u989d\u4e0a\u671f\u53d1\u751f\u989d"]
    for pg, label in zip(page_ids, labels, strict=True):
        head, page = pages[pg - 2], pages[pg - 1]
        insist(head, label)
        if notice:
            insist(norm(head).split(label)[-1] + norm(page)[:90], "\u5355\u4f4d:\u5143", "\u9879\u76ee\u8c03\u6574\u524d\u91d1\u989d\u8c03\u6574\u540e\u91d1\u989d\u8c03\u6574\u91d1\u989d")
        line, vals = numbers(page, "1." + PARENT, 3 if notice else 2)
        rows.append([pg, line])
        matrix.append(vals)
    sums = [a + b == c for a, b, c in zip(*matrix, strict=True)]
    deltas = [a + d == b for a, b, d in matrix] if notice else []
    corrected = [amount(r[1 if notice else 0]) for r in matrix]
    links = [["20190630", corrected[0]], ["20190930", corrected[2]]]
    return dict(pages=page_ids, references=rows, corrected=corrected, deltas=deltas, adds=sums,
                topic="dated_adjustment" if notice else "dated_statements", signed=links,
                original=[amount(r[0]) for r in matrix] if notice else [])


def same_lines(first, second):
    require({k: v for k, v in first.items() if k != "references"}
            == {k: v for k, v in second.items() if k != "references"}, "Different issued readings")
    return dict(first, references=[first["references"], second["references"]])


def separate_years(key, pages):
    """Keep the issuer table headed company separate from the auditor's explicitly consolidated table."""
    insist(pages[0], "\u6d59\u6c5f\u4ec1\u667a\u80a1\u4efd\u6709\u9650\u516c\u53f8")
    audit = key == "1208444767"
    if audit:
        insist(pages[0], "\u5927\u534e\u4f1a\u8ba1\u5e08\u4e8b\u52a1\u6240")
        insist(pages[4], "2018\u30012019\u5e74\u5ea6\u5408\u5e76\u8d22\u52a1\u62a5\u8868", "\u91d1\u989d\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143", "\u66f4\u6b63\u524d\u91d1\u989d\u66f4\u6b63\u540e\u91d1\u989d", "\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u91d1\u989d")
        insist(pages[5], "\u5408\u5e76\u5229\u6da6\u8868(2018\u5e74\u5ea6)", "\u5408\u5e76\u5229\u6da6\u8868(2019\u5e74\u5ea6)")
        tab = pages[5].splitlines()
        start = [i for i,r in enumerate(tab) if norm(r) == "(2019\u5e74\u5ea6)"]
        require(len(start) == 1, "No unique 2019 consolidated heading")
        line, triple = numbers("\n".join(tab[start[0]:]), "\u5f52\u5c5e\u4e8e\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6", 3)
        ref = [6, line + start[0]]
    else:
        insist(pages[0], "002629", "2019\u5e74\u5ea6\u5408\u5e76\u5229\u6da6\u8868")
        insist(pages[1], "\u91d1\u989d\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143", "\u5408\u5e76\u5229\u6da6\u8868(2018\u5e74\u5ea6)")
        insist(pages[2], "\u516c\u53f8\u5229\u6da6\u8868(2019\u5e74\u5ea6)", "\u66f4\u6b63\u524d\u91d1\u989d\u66f4\u6b63\u540e\u91d1\u989d", "\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u91d1\u989d")
        tab = pages[2].splitlines()
        line, triple = numbers(pages[2], "\u7684\u51c0\u5229\u6da6", 3)
        require(line >= 2 and norm(tab[line - 2]) == "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005", "Unexpected parent concept")
        ref = [3, line]
    before, after, delta = triple
    require(before != after and before + delta == after, "Inconsistent reported adjustment")
    return dict(topic="consolidated_audit" if audit else "company_heading", pages=[5, 6] if audit else [2, 3],
                original=amount(before), adjusted=amount(after), delta=amount(delta), references=[ref],
                signed=[["20191231", amount(after)]] if audit else [])


def physical(points, column_starts, y0):
    """Locate the original, corrected and change headings independently of the printed amounts."""
    from scripts.cn_prior_scaled import axes
    positions = []
    captions = ("\u66f4\u6b63\u524d\u91d1\u989d", "\u66f4\u6b63\u540e\u91d1\u989d", "\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u91d1\u989d")
    for header, left in zip(captions, column_starts, strict=True):
        hits = []
        for y, row in axes(points):
            if abs(y - y0) > 12:
                continue
            group = [(x, t) for x, t in row if left - 3 <= x < left + 76]
            if "".join(w for _, w in group) == header:
                hits.append(round(group[0][0]))
        require(len(hits) == 1, "Unverified correction heading positions")
        positions.append(hits[0])
    return positions


def geometry(file, key, detail):
    from scripts.cn_prior_scaled import axes, page_chars
    audit = key == "1208444767"
    head = page_chars(file, 5 if audit else 3)
    cells = page_chars(file, 6) if audit else head
    data = {}
    for engine in ("pdfium", "pypdf"):
        starts = physical(head[engine], [262, 351, 426] if audit else [219, 318, 407], 142 if audit else 507)
        require(72 <= starts[2] - starts[1] <= 97 and 82 <= starts[1] - starts[0] <= 105, "Invalid spacing")
        rows = [row for y, row in axes(cells[engine]) if abs(y - (159 if audit else 316)) <= 4]
        require(len(rows) == 1, "Unclear adjustment row")
        columns = ["", "", "", ""]
        for x, word in rows[0]:
            columns[sum(x >= b - 10 for b in starts)] += word
        require(columns[0] == ("\u5f52\u5c5e\u4e8e\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6" if audit else ""), "Unknown physical allocation label")
        for field, text in zip(("original", "adjusted", "delta"), columns[1:], strict=True):
            require(amounts(text) == [detail[field]], "Adjustment layout and signed reading disagree")
        data[engine] = dict(start=starts, header=pin(head[engine]), table=pin(cells[engine]))
    return data


def two_reads(data, key):
    pages = data["pages"]
    left, right = (pages[k] for k in ("pdfium", "pypdf"))
    require(len(left) == len(right) > 0 and not any(data["issues"].values()), "Incomplete paired notice")
    if key in ("1208444764", "1208444767"):
        return same_lines(*(separate_years(key, view) for view in (left, right)))
    if key in ("1207951249", "1207951257"):
        return same_lines(*(paired_interims(key, view) for view in (left, right)))
    if key in ("1203017865", "1203017866"):
        require(all(not norm(p) for view in (left, right) for p in view), "Unreviewed native audit text")
        return dict(topic="no_native_text", pages=[], signed=[])
    if key == "59790401":
        for view in (left, right):
            insist(view[0], "\u65b9\u6b63\u8bc1\u5238\u80a1\u4efd\u6709\u9650\u516c\u53f8", "\u62db\u80a1\u8bf4\u660e\u4e66")
            insist(view[239], "\u5408\u5e76\u5229\u6da6\u8868\u5355\u4f4d:\u4e07\u5143\u9879\u76ee2010\u5e74\u5ea62009\u5e74\u5ea62008\u5e74\u5ea6")
        return dict(topic="earlier_years", pages=[240], signed=[])
    if key in ("59790400", "1203017880"):
        a, b = (placement(key, view) for view in (left, right))
        require(a[1] == b[1] and [x[0] for x in a[0]] == [x[0] for x in b[0]], "Inconsistent offered periods")
        topic = "listing_unaudited" if key == "59790400" else "offering_reviewed_unaudited"
        return dict(topic=topic, pages=[x[0] for x in a[0]], lines=[a[0], b[0]],
                    signed=[[NOTES[key][1], a[1][0]]], comparative=a[1][1])
    a, b = (correction(key, view) for view in (left, right))
    require(a == b, "Different native correction evidence")
    return dict(topic=a[1], pages=a[0], columns=a[2], signed=[])


def review(path, data, code, period, proof, *, file=None):
    key = path.split("/")[-1].split(".")[0]
    require(pin(data) == proof, "Changed initial evidence")
    if key in ALLOCATION:
        detail = allocation(data, code, period, proof)
    elif key == COMPARATIVE:
        require((code, period) == ("603042", "20180331"), "Different comparative report")
        reading = interim(data, code, period, proof)
        require(reading["complete"] and reading["status"] == "direct" and not any(reading["conflict"])
                and len(reading["common"]) == 1, "Unconfirmed interim comparative")
        page, label, current, previous, before = reading["common"][0]
        require(page == 13 and label == "statement_pair" and previous and not before, "Unexpected comparative column")
        detail = dict(topic="prior_comparison", pages=[page], signed=[["20170331", previous]],
                      verification=pin(reading), current=current)
    else:
        require((code, period) == NOTES[key][:2], "Unknown public exception")
        detail = two_reads(data, key)
        if key in ("1208444764", "1208444767"):
            detail["geometry"] = geometry(file, key, detail)
    return dict(code=code, period=period, stamp=path[10:20].replace("-", ""), source=data["source"],
                proof=proof, **detail)
