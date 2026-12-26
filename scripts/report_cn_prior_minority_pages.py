"""Two independent readings of the competing issuer allocations, including quarterly control totals."""
from __future__ import annotations

import argparse
from decimal import Decimal
from fractions import Fraction
import json
from pathlib import Path
import re
import unicodedata

from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_documents import PAPERS, YEARS
from scripts.cn_prior_text import cached
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_statement_evidence import require

SOURCES = {
    "finalpage/2016-10-28/1202796853.PDF": ("000912", "20160930",
                                               "d754f79b27f33f305d0c2ce759777e50c2325b914c2f10cb6b693715f9fea08e"),
    "finalpage/2015-10-23/1201715301.PDF": ("000912", "20150930",
                                               "57e936cdd08910bd9b7e7cd2b6f0fd6881175a8ca18250a712c07a8f32366086"),
    "finalpage/2013-10-26/63195554.PDF": ("600249", "20130930",
                                               "c03ec07c8d3dab6469e488a36ebe2b5bfbc114f3a582e594ab8a62250fe1942e"),
    "finalpage/2012-10-27/61720981.PDF": ("600249", "20120930",
                                               "312fb7ce468afb259b343a9999cb8137da8a9bc4953fe3676e848aea7c0e483b"),
    "finalpage/2016-03-14/1202039558.PDF": ("000912", "20151231",
                                               "f04a55baa221304fa70c8ef4c9878d02b8310715052ca61c86a4e812b28b0dd4"),
    "finalpage/2016-03-01/1202008819.PDF": ("000912", "20151231",
                                               "2c415ce1c714509e708f1b0613237c82a33a9cd8337b655eb7b2ce71ca1a681a"),
}
CELL = re.compile(r"-?(?:[1-9]\d{0,2}(?:,\d{3})*|0)\.\d{2}")
GROUP = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"
NCI = "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca"
SUMMARY = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
FOUR = "\u672c\u671f\u91d1\u989d(7-9\u6708)\u4e0a\u671f\u91d1\u989d(7-9\u6708)\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)\u4e0a\u5e74\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)"
YTD = "\u5408\u5e76\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868"


def clean(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s).replace("\u2212", "-"))


def money(value):
    require(CELL.fullmatch(value), "Unverified precision on the public amount")
    return int(Decimal(value.replace(",", "")) * 100)


def row(text, n, *, suffix=""):
    """Parse all adjacent exact two-decimal values, preserving the sign of each displayed cell."""
    cells, at = [], 0
    for _ in range(n):
        hit = CELL.match(text, at)
        require(hit, "Incomplete table")
        cells.append(money(hit[0]))
        at = hit.end()
    require(text[at:] == suffix, "Unexplained number or footnote in the row")
    return cells


def triple(value, n):
    """Read three adjacent rows from one consolidated income table before using any target amount."""
    start = re.search(r"\u4e94\u3001\u51c0\u5229\u6da6\(\u51c0\u4e8f\u635f\u4ee5[\u201c\"]-[\u201d\"]\u53f7\u586b\u5217\)", value)
    require(start and value.count(GROUP) == 1 and value.count(NCI) == 1, "Wrong net earnings section")
    total, tail = value[start.end():].split(GROUP)
    parent, extra = tail.split(NCI)
    minority = re.split(r"\u516d\u3001|\u516c\u53f8\u6cd5\u5b9a\u4ee3\u8868\u4eba", extra, maxsplit=1)[0]
    columns = [row(field, n) for field in (total, parent, minority)]
    blocks = [list(z) for z in zip(*columns, strict=True)]
    require(all(a == p + m for a, p, m in blocks), "Printed net income does not balance")
    return blocks


def lth_summary(text):
    require("\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf" in text and "\u25a1\u662f\u221a\u5426" in text and text.count(SUMMARY) == 1,
            "Unverified summary period or adjustment declaration")
    tail = text.split(SUMMARY + "(\u5143)")[-1]
    match = re.fullmatch("".join("(" + CELL.pattern + ")" + suffix for suffix in ("", "%", "", "%")),
                         tail.split("\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664")[0])
    require(match, "Expected quarterly and cumulative net amounts and percentages")
    return [money(x) for x in match.groups()]


def four_quarters(text):
    head = "\u7b2c\u4e00\u5b63\u5ea6\u7b2c\u4e8c\u5b63\u5ea6\u7b2c\u4e09\u5b63\u5ea6\u7b2c\u56db\u5b63\u5ea6"
    require(head in text and text.count(SUMMARY) >= 2 and "\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6307\u6807" in text, "Wrong annual table")
    top, bottom = text.split(head, 1)
    quarters = row(bottom.split(SUMMARY)[1].split("\u5f52\u5c5e\u4e8e")[0], 4)
    annual = CELL.match(top.split(SUMMARY + "(\u5143)")[-1])
    require(annual and sum(quarters) == money(annual[0]), "Quarterly sum differs from annual")
    return dict(quarters=quarters, sum=sum(quarters), first_three=sum(quarters[:3]))


def interpret(pages, code, period):
    def page(pg):
        return clean(pages[pg - 1])
    if period == "20151231":
        return four_quarters(page(7))
    if code == "000912":
        require(YTD in page(19) and "\u5355\u4f4d:\u5143" in page(19) and "\u672c\u671f\u53d1\u751f\u989d\u4e0a\u671f\u53d1\u751f\u989d" in page(19),
                "Unverified cumulative group table")
        main = triple(page(20), 2)
        single = triple(page(16), 2)
        summary = lth_summary(page(3))
        require(single[0][1] == summary[0] and main[0][1] == summary[2], "Quarter and interim conflict")
        return dict(ytd=main, quarter=single, summary=summary)
    require(code == "600249" and period in ("20120930", "20130930"), "Unknown original issue")
    is_new = period == "20130930"
    top = 13 if is_new else 11
    require("\u5408\u5e76\u5229\u6da6\u8868" in page(top) and "\u5355\u4f4d:\u5143" in page(top) and FOUR in page(top),
            "Missing four durations on the same table")
    values = triple(page(top + 1), 4)
    summary = page(4 if is_new else 3)
    if is_new:
        require("\u8c03\u6574\u540e\u8c03\u6574\u524d" in summary and "\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b(1-9\u6708)" in summary,
                "Missing before and after labels")
        nums = row(summary.split(SUMMARY)[1].split("\u5f52\u5c5e\u4e8e")[0], 4)
        require(nums[:2] == [x[1] for x in values[2:]], "Different interim columns")
    else:
        nums = row(summary.split(SUMMARY + "(\u5143)")[1].split("\u57fa\u672c\u6bcf\u80a1\u6536\u76ca")[0], 3)
        require(nums[:2] == [values[0][1], values[2][1]], "Different original amounts")
    return dict(ytd=values[2:], quarter=values[:2], summary=nums)


def basis_change(now, then):
    """Percent change in hundredths of a percentage point for the disclosed positive original basis."""
    require(then != 0, "Undefined percentage")
    return round(Fraction((now - then) * 10000, abs(then)))


def audit(files):
    series = list(SOURCES)
    current, first, lm, earlier, revised, cancelled = [files[k]["verified"] for k in series]
    old, reported = first["ytd"][0], current["ytd"][1]
    require(old[1] > 0 > reported[1] and old[0] == reported[0] and old[1:] == reported[2:0:-1] and first["quarter"][0] == current["quarter"][1],
            "Different comparative pair or standalone quarter")
    require(revised == cancelled and old[1] == revised["first_three"] and revised["quarters"][2] == first["quarter"][0][1],
            "Changed annual control")
    rate = current["summary"][-1]
    before, after = [basis_change(current["ytd"][0][1], x[1]) for x in (old, reported)]
    require(before == rate != after, "Unexpected original percentage check")
    first_y, later_y = earlier["ytd"][0], lm["ytd"][1]
    require(lm["summary"][2] == first_y[1] and first_y[0] == later_y[0] and first_y[1] < 0 < later_y[1],
            "Different before and after values")
    cumulative_delta = later_y[1] - first_y[1]
    single_delta = lm["quarter"][1][1] - earlier["quarter"][0][1]
    return dict(rate=rate, alternative_rate=after, cumulative=cumulative_delta, september_quarter=single_delta,
                implied_half=cumulative_delta - single_delta)


def verify(base, cache):
    files = {}
    for key, (code, period, expected) in SOURCES.items():
        annual = period == "20151231"
        file, version = resolve(key, [base / (YEARS if annual else PAPERS)])
        require(version == expected, "Changed fixed public statement")
        data, proof = cached(file, version, cache / ("annual" if annual else "texts"))
        require(not any(data["issues"].values()), "Incomplete statement readings")
        a, b = [interpret(data["pages"][engine], code, period) for engine in ("pdfium", "pypdf")]
        require(a == b, "Readers disagree about income columns")
        files[key] = dict(digest=version, text=proof, verified=a)
    checks = audit(files)
    evidence = {p: dict(digest=v["digest"], text=v["text"], fields=pin(v["verified"])) for p, v in files.items()}
    paired = {}
    for p, v in files.items():
        code, period, _ = SOURCES[p]
        if period.endswith("0930"):
            paired[code + "/" + period] = [[amount(n) for n in t] for t in v["verified"]["ytd"]]
    return dict(readings=evidence, checked=checks, paired=paired, results=pin(files),
                strategy_input_approved=False, returns_examined=False, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    args = cli.parse_args()
    print(json.dumps(verify(args.base, args.cache), sort_keys=True))
