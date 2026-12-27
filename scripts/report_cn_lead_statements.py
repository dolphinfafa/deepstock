"""Check printed statement cells for two dated C1 leads. Never change the original statement or date."""
from __future__ import annotations

import argparse
from decimal import Decimal
import gzip
import json
from pathlib import Path
import re

from deepstock.data.store import digest
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import DEFAULT, ROOT, locations, manifest
from scripts.capture_cn_comparative_leads import FOLDER_NAME, check, site
from scripts.cn_comparative_gaps import LOCKS, pin, require
from scripts.cn_prior_scaled import axes, page_chars
from scripts.cn_prior_text import cached
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_interim_comparisons import norm


DOCUMENTS = [
    ("finalpage/2016-04-28/1202261842.PDF", 12,
     "9a83c2d71624681a9e727b6b09b8060b5abc4c2cea3599555c6cd42f0ad644dd",
     "67224c5bf242c4be7220586905f67928bf8fd0a370e7e965e60fa1e54a535fbc"),
    ("finalpage/2016-04-30/1202284444.PDF", 1,
     "840de79ba31ffcf6ad45e4f15bd3ecb5ada215ff186726c28eae0313cad2f4bd",
     "ad2304c70dae27276117ebb54648c7b65e8a4092735a27186e9078e9fc4c1ba4"),
    ("finalpage/2016-04-30/1202284455.PDF", 12,
     "287f4cca0b41cd2e1abf3d03a7cdbfead09fd4c37f0f72f085a202e24bf42c65",
     "71a038fb6bf4656b0c7f0dce389343677db2ffa75af1c4054859320255ae1d91"),
    ("finalpage/2016-07-12/1202464786.PDF", 99,
     "4953748c968bb4f96fdbcbb0938cc40b5e9a17b85c79e46d5258e0e159f910bf",
     "ca438400f5b6d0debf17859f7005e4b0ce6e7d363b36476b8ff4571dee816477"),
    ("finalpage/2016-09-30/1202737320.PDF", 94,
     "cc8efd71e5a4e9b3ad592acff3b55a2be62bbaf16219a2dffc927d2cefd846be",
     "361e39d9bcf5fde5b13955aff90a585fc432c85a23f7612ecb6fad8f5f43accd"),
    ("finalpage/2016-09-30/1202737321.PDF", 3,
     "43a27ba73be9d9930a405c985685e46666747ddcf3900f19258e2a88179051ca",
     "d6cce881920e0567edee881f2f163470ddbc638e10d8a824510a5e74b9bb2f7e"),
    ("finalpage/2015-04-30/1200946979.PDF", 18,
     "b6ca39f36f64cef95900caf48c48e1ccd892855e30e6faefe95085bd0bb36496",
     "ca7f19517e5e7f193ad68ca12bccaa856347450808dd1a0634f8daeeba023ce0"),
]
IMAGES = "356cb70ac52284add56c8a8c0a9f967ab699ef4d423c6d04730163f484f3c064"
DEST = "lead-statements"
# Crop boundaries in points, based on original printed headings. Always keep the intervening blanks.
BOUNDARIES = {
    "Q": (170, 280, 406), "I": (302, 432, 554), "H": (248, 355, 461), "C": (337, 450, 547),
    "P": (330, 445, 546), "U": (322, 464, 552), "X": (171, 272, 357), "Y": (250, 393, 545),
    "R": (150, 253, 347), "N": (344, 458, 555),
}
FIELDS = {
    (0, 3): "Q", (0, 9): "I", (0, 10): "I", (2, 3): "Q", (2, 9): "I", (2, 10): "I",
    (3, 6): "H", (3, 37): "C", (3, 38): "P", (4, 60): "U", (4, 68): "N",
    (5, 2): "X", (5, 3): "Y", (6, 3): "Q", (6, 12): "I", (6, 13): "I", (6, 14): "I",
}
PARENT = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"
SHARE = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
MINORITY = "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca"
SALES = "\u8425\u4e1a\u6536\u5165"
UNIT = "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01"
NET = "\u3001\u51c0\u5229\u6da6(\u51c0\u4e8f\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)"
SIGN = re.compile(r"-?(?:0|[1-9][0-9]{0,2}(?:,[0-9]{3})*)\.[0-9]{2}")


def cents(token, *, missing=False):
    if missing and not token:
        return None
    if token == "0.0":
        return 0
    require(SIGN.fullmatch(token) and token != "-0.00", "Missing sign, precision or grouping")
    return int(Decimal(token.replace(",", "")) * 100)


def grid(points, kind):
    lines = []
    for y, raw in axes(points):
        fields = [""] * 4
        for x, value in raw:
            fields[sum(x >= edge for edge in BOUNDARIES[kind])] += value
        lines.append(fields)
    return lines


def pair(lines, i, label, *, missing=False, wrap=0):
    name = "".join(row[0] for row in lines[i:i + wrap + 1])
    require(name == label and all(not a and not b for _, a, b, _ in lines[i+1:i+wrap+1]),
            "Different or competing statement label")
    return [cents(lines[i][1], missing=missing), cents(lines[i][2])]


def headers(lines, index, first="\u672c\u671f\u91d1\u989d", second="\u4e0a\u671f\u91d1\u989d"):
    require(lines[index][1:3] == [first, second], "Changed time columns")


def lead_text(data):
    for k in (0, 2, 6):
        year = "2015" if k == 6 else "2016"
        require("\u516c\u53f8\u4ee3\u7801:600145" in data[k][0] and year + "\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a" in data[k][0]
                and ("\u66f4\u6b63\u7248" in data[k][0]) == (k == 2)
                and "\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u672a\u7ecf\u5ba1\u8ba1" in data[k][2] and "\u4e3b\u8981\u8d22\u52a1\u6570\u636e" + UNIT in data[k][2],
                "Wrong quarter, version or units")
    require(all(s in data[1][0] for s in ("600145", "2016\u5e744\u670828\u65e5", "\u4e00\u5b63\u5ea6\u62a5\u544a", "\u4e0a\u4f20\u4e86\u9519\u8bef\u7248\u672c",
            "\u66f4\u6b63\u540e\u5168\u6587\u91cd\u65b0\u62ab\u9732", "\u672c\u6b21\u66f4\u6b63\u4e0d\u4f1a\u5bf9\u516c\u53f82016\u5e74\u7b2c\u4e00\u5b63\u5ea6\u4e1a\u7ee9\u9020\u6210\u5f71\u54cd")), "Different correction")
    require("\u516c\u53f8\u4ee3\u7801:600777" in data[3][0] and "\u672c\u534a\u5e74\u5ea6\u62a5\u544a\u672a\u7ecf\u5ba1\u8ba1" in data[3][0]
            and "2016\u5e74\u534a\u5e74\u5ea6\u62a5\u544a" in data[3][0] and UNIT in data[3][5]
            and "\u672c\u62a5\u544a\u671f(1-6\u6708)\u4e0a\u5e74\u540c\u671f" in data[3][5], "Wrong first-half release")
    issuer = "\u5c71\u4e1c\u65b0\u6f6e\u80fd\u6e90\u80a1\u4efd\u6709\u9650\u516c\u53f8"
    require(all(issuer in data[k][0] for k in (3, 4, 5))
            and "2016\u5e741-6\u6708\u8d22\u52a1\u62a5\u8868\u53ca\u5ba1\u8ba1\u62a5\u544a" in data[4][0]
            and "\u5408\u5e76\u53ca\u516c\u53f8\u5229\u6da6\u88684" in data[4][1] and not any(data[4][2:11]), "Different audit or image range")
    require(all(v in data[5][0] for v in ("600777", "2016-117", "2016\u5e747\u670812\u65e5", "\u672a\u7ecf\u5ba1\u8ba1\u76842016\u5e74\u534a\u5e74\u5ea6\u62a5\u544a",
            "2016\u5e749\u670829\u65e5", "\u51fa\u5177\u7684\u4f17\u4f1a\u5b57(2016)\u7b2c5939\u53f7", "2016\u5e741-6\u6708\u8d22\u52a1\u62a5\u8868\u53ca\u5ba1\u8ba1\u62a5\u544a")),
            "Different dated explanation")
    for s in data[5][1:]:
        require("\u5ba1\u8ba1\u62a5\u544a\u6570\u636e(\u5355\u4f4d:\u4eba\u6c11\u5e01,\u5143)2016\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u6570\u636e(\u5355\u4f4d:\u4eba\u6c11\u5e01,\u5143)" in s,
                "Unverified column order or yuan")
    require("\u5408\u5e76\u5229\u6da6\u8868\u9879\u76ee" in data[5][1] and "\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e" in data[5][2], "Wrong tables")
    for n in (60, 68):
        require(all(x in data[4][n - 1] for x in ("2016\u5e741-6\u6708\u8d22\u52a1\u62a5\u8868\u9644\u6ce8", "\u91d1\u989d\u5355\u4f4d\u4e3a\u4eba\u6c11\u5e01\u5143",
                "\u5408\u5e76\u8d22\u52a1\u62a5\u8868\u9879\u76ee\u9644\u6ce8")), "Wrong audit period, currency or scope")


def first(data, grids):
    cases = {}
    for k in (0, 2, 6):
        page, h, n = {0: (9, 38, 18), 2: (9, 37, 17), 6: (12, 14, 7)}[k]
        a, b, c = grids[k, 3], grids[k, page], grids[k, page + 1]
        headers(a, 20, "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b", "\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b")
        headers(b, h)
        raw = data[k][page - 1]
        head = "\u5408\u5e76\u5229\u6da6\u88682015\u5e741\u20143\u6708" if k == 6 else "\u5229\u6da6\u88682016\u5e741\u20143\u6708"
        require(head in raw and UNIT + "\u5ba1\u8ba1\u7c7b\u578b:\u672a\u7ecf\u5ba1\u8ba1" in raw, "Different statement heading")
        if k != 6:
            require("\u5408\u5e76\u5229\u6da6\u8868" not in raw and "\u6bcd\u516c\u53f8\u5229\u6da6\u8868" not in raw and PARENT not in data[k][page],
                    "Do not overstate the scope of the unqualified line")
        cases[str(k)] = dict(sales=pair(a, 21, SALES, missing=k == 2), owner=pair(a, 22, SHARE, wrap=1),
                             revenue=pair(b, h + (2 if k == 6 else 1), ("\u5176\u4e2d:" if k == 6 else "\u4e00\u3001") + SALES,
                                          missing=k == 2),
                             net=pair(c, n, ("\u4e94" if k == 6 else "\u56db") + NET))
    require("\u6bcd\u516c\u53f8\u5229\u6da6\u88682015\u5e741\u20143\u6708" in data[6][12], "Missing parent-only statement")
    headers(grids[6, 13], 41)
    cases["6"].update(parent=pair(grids[6, 13], 8, PARENT), minority=pair(grids[6, 13], 9, MINORITY),
                      company=pair(grids[6, 14], 20, "\u56db" + NET))
    return cases


def second(data, grids, raw):
    a, b, c, d, e = (grids[k] for k in ((3, 6), (3, 37), (3, 38), (5, 2), (5, 3)))
    require(a[13][1] == "\u672c\u62a5\u544a\u671f" and a[14][2] == "\u4e0a\u5e74\u540c\u671f" and a[15][1] == "(1-6\u6708)",
            "Different half-year summary header")
    for page, scope in ((37, "\u5408\u5e76"), (38, "\u6bcd\u516c\u53f8")):
        require(scope + "\u5229\u6da6\u88682016\u5e741\u20146\u6708" + UNIT in data[3][page - 1], "Different statement scope")
        headers(grids[3, page], 4, "\u672c\u671f\u53d1\u751f\u989d", "\u4e0a\u671f\u53d1\u751f\u989d")
    require(d[2][1] == e[3][1] == "\u5ba1\u8ba1\u62a5\u544a\u6570\u636e" and d[3][2] == e[4][2] == "\u62a5\u544a\u6570\u636e"
            and e[2][2] == "2016\u5e74\u534a\u5e74\u5ea6" and e[5][1] == e[6][2] == "(\u5355\u4f4d:\u4eba\u6c11\u5e01,\u5143)",
            "Different explanation layout")
    require("".join(row[0] for row in e[8:11]) == SHARE and not any(e[8][1:3] + e[10][1:3]),
            "Competing attributed row")
    note, cash, sales = grids[4, 60], grids[4, 68], grid(raw, "R")
    require(note[9][0] == "5.32\u672a\u5206\u914d\u5229\u6da6" and note[13][0] == "\u8c03\u6574\u540e\u5e74\u521d\u672a\u5206\u914d\u5229\u6da6"
            and note[14][0] == "\u52a0:\u672c\u671f\u5f52\u5c5e\u4e8e\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6" and note[19][0] == "\u671f\u672b\u672a\u5206\u914d\u5229\u6da6"
            and all(x[1] == "-" for x in note[15:19]), "Different retained earnings note")
    require("5.33\u8425\u4e1a\u6536\u5165\u53ca\u8425\u4e1a\u6210\u672c" in data[4][59] and "2016\u5e741-6\u67082015\u5e74\u5ea6" in data[4][59]
            and sales[26][0] == "\u5408\u8ba1" and "5.45.1\u73b0\u91d1\u6d41\u91cf\u8868\u8865\u5145\u8d44\u6599" in data[4][67], "Wrong audited note")
    headers(cash, 6, "2016\u5e741-6\u6708", "2015\u5e74\u5ea6")
    return dict(sales=pair(a, 16, SALES), owner=pair(a, 17, SHARE), revenue=pair(b, 6, "\u5176\u4e2d:" + SALES),
                net=pair(b, 35, "\u4e94" + NET), parent=pair(b, 36, PARENT), minority=pair(b, 37, MINORITY),
                company=pair(c, 24, "\u56db" + NET), sales_change=pair(d, 8, SALES),
                minority_change=pair(d, 23, MINORITY), statement_change=pair(e, 7, SALES),
                owner_change=pair(e, 9, ""), retained=[cents(note[i][1]) for i in (13, 14, 19)],
                audited_sales=cents(sales[26][1]), audited_net=pair(cash, 8, "\u51c0\u5229\u6da6"))


def verify_sums(q, h):
    def total(r):
        return all(m + n == t for m, n, t in zip(r["parent"], r["minority"], r["net"], strict=True))

    original, revised, prior = q["0"], q["2"], q["6"]
    require(total(prior) and prior["sales"] == prior["revenue"] and prior["owner"] == prior["parent"]
            and prior["parent"] != prior["company"], "Earlier quarterly attribution failed")
    require(original["owner"] == revised["owner"] and original["net"] == revised["net"]
            and original["owner"][0] == original["net"][0] and original["owner"][1] == prior["parent"][0]
            and original["net"][1] == prior["net"][0] != prior["parent"][0], "Prior net and parent are distinct")
    require(original["sales"][0] == original["revenue"][0] == 0
            and revised["sales"][0] is None and revised["revenue"][0] is None
            and original["sales"][1] != original["revenue"][1] == revised["sales"][1] == revised["revenue"][1]
            == prior["sales"][0], "Different turnover revision or lost blank")
    start, adj, end = h["retained"]
    require(total(h) and h["owner"] == h["parent"] != h["company"] and h["revenue"] == h["sales"]
            and h["sales_change"] == h["statement_change"] == [h["audited_sales"], h["sales"][0]]
            and h["owner_change"] == [adj, h["parent"][0]] and h["minority_change"][1] == h["minority"][0]
            and adj != h["parent"][0] and start + adj == end and h["audited_net"][0] == adj + h["minority_change"][0],
            "Wrong audit period, order, arithmetic or attribution")


def originals(base):
    lead = check("additional", json.loads((base / ROOT / FOLDER_NAME / "additional.json").read_bytes()))
    recent, held = manifest(base, "additional"), manifest(base, "previous")
    files = []
    for i, (path, count, sha, expected) in enumerate(DOCUMENTS):
        if i in (0, 3, 6):
            source, scope = (held, "previous") if i == 3 else (recent, "additional")
            fileset = locations(base, scope)
            require(source[path][:2] == {0: ["20160331", "600145"], 3: ["20160630", "600777"],
                    6: ["20150331", "600145"]}[i], "Different original release")
        else:
            fileset = site(base, "additional")
            uses = ([[n, "20160331", "comparison"] for n in (202, 203, 204)] if i < 3
                    else [[n, "20160630", "interim"] for n in (309, 310)])
            require(lead[path][5] == uses and lead[path][0] == ("600145" if i < 3 else "600777")
                    and lead[path][1] == ("20160430" if i < 3 else "20160930"), "Different notice date")
        file, actual = resolve(path, fileset)
        require(sha == actual, "Changed report")
        files.append(file)
    return files


def audit_images(root, file, *, refresh=False):
    from scripts.report_cn_advanced_scan import recognize

    path, length, source, proof = DOCUMENTS[4]
    folder = root / "lead-ocr43"
    obj = json.loads(gzip.decompress((folder / (IMAGES + ".json.gz")).read_bytes()))
    require(pin(obj) == IMAGES and [obj[k] for k in ("path", "source", "proof")] == [path, source, proof]
            and obj["reader"] == "Windows.Media.Ocr" and not obj["strategy_input_approved"]
            and not obj["outcomes_examined"] and obj["holdout_locked"], "Changed OCR register")
    rows = obj["rows"]
    require([(r["page"], r["scale"]) for r in rows] == [(i, s) for i in range(3, 12) for s in (2.2, 2.8, 3.4)],
            "Incomplete three-scale image review")
    if refresh:
        import pypdfium2

        with pypdfium2.PdfDocument(str(file)) as doc:
            require(len(doc) == length and digest(file) == source, "Unknown scanned document")
            for r in rows:
                require(recognize(doc, r["scale"], page_number=r["page"]) == r["words"], "Different OCR")
    require(all(r["words"] and r["error"] is None for r in rows), "Unresolved image read")
    return IMAGES


def capture(base, root, *, refresh=False):
    files = originals(base)
    docs = []
    for file, (path, count, sha, expected) in zip(files, DOCUMENTS, strict=True):
        doc, key = cached(file, sha, root / "comparative", refresh=refresh)
        require(key == expected and not any(doc["issues"].values())
                and all(len(pp) == count for pp in doc["pages"].values()), "Changed native text")
        docs.append(doc)
    images = audit_images(root, files[4], refresh=refresh)
    points = {(k, n): page_chars(files[k], n) for k, n in FIELDS}
    result = {}
    for engine in ("pdfium", "pypdf"):
        data = [[norm(p) for p in doc["pages"][engine]] for doc in docs]
        lead_text(data)
        grids = {key: grid(points[key][engine], kind) for key, kind in FIELDS.items()}
        q, h = first(data, grids), second(data, grids, points[4, 60][engine])
        verify_sums(q, h)
        result[engine] = dict(quarter=q, half=h)
    require(result["pdfium"] == result["pypdf"] and all(digest(f) == row[2] for f, row in zip(files, DOCUMENTS)),
            "Readers or originals disagree")
    packet = result["pypdf"]
    physical = [[k, n, pin(values)] for (k, n), values in sorted(points.items())]
    return packet, physical, images


def compact(q, h):
    # Preserve absolute signs in integer fen. Hash only independently identified positions, never OCR amounts.
    verify_sums(q, h)
    earlier = [q["6"][k][0] for k in ("owner", "net", "minority", "company")]
    values = {"quarter": [q["0"]["owner"][0], q["2"]["owner"][0], *earlier],
              "half": [h["parent"][0], h["owner_change"][0], h["parent"][1], h["net"][0],
                       h["audited_net"][0], h["company"][0]]}
    return {k: [amount(n) for n in group] for k, group in values.items()}


def report(base, root, *, refresh=False, save=False):
    data, physical, images = capture(base, root, refresh=refresh)
    values = compact(data["quarter"], data["half"])
    packet = dict(documents=pin(DOCUMENTS), pages=physical, images=images, checks=pin(data), values=values,
                  verified_inputs=0, provider_values_used=False, **LOCKS)
    proof = pin(packet)
    if save:
        private = dict(statements=data, pages=physical, summary=proof, **LOCKS)
        persist(root / "lead-amounts", private)
        require(persist(base / ROOT / DEST, packet) == proof, "Changed filed evidence")
    return dict(proof=proof, checks=pin(data), originals=len(DOCUMENTS), pages=len(physical),
                images=images, readings=27, provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
