"""Verify the 002132 correction and the signed summary and statement columns on the original hosts."""
from __future__ import annotations

import json

from scripts.capture_cn_advanced_documents import observation
from scripts.cn_listing_directory import params, publication, read_page
from scripts.cn_primary_locations import SHARE, amount, interval, norm, parent_line, signed
from scripts.cn_prior_text import cached
from scripts.cn_public_reports import resolve
from scripts.report_cn_other_readings import SAFETY, persist, pin, require

FOLDER = "cn-002132-revisions-20261228"
Q = ("002132", "9900002723", "20150319", "20150327")
OLD = "finalpage/2014-10-28/1200342143.PDF"
NEW = "finalpage/2015-03-23/1200730166.PDF"
SHORT = "finalpage/2015-03-23/1200730165.PDF"
LETTER = "finalpage/2015-03-23/1200730163.PDF"
PERIOD = "20140930"
DAYS = ("20141028", "20150323")
PAGE = "71b4cf62726b0c1706d160cfeb40e0b381eb775a71439e0dc4009c7671d598d8"
TITLES = "e06001288a9ea898e1168a0d6440d35ce839688959d9f8a64c502d71fb13a0d7"
OVERLAP = "67fbd995ed05c5bb749f3f26d91f911f1d666f6fc9c8e5b94c23ee3cf153c338"
NOTICE = "d6dc43924e803c8ed2528897f456a1e9f169b784ea21303dd6a8075cbeb60721"
NATIVE = "fb2822aab08a5f7f07ed95656b0c4655c2b179c706e1e0cb63fe2154d7de5300"
ISSUER = "\u6cb3\u5357\u6052\u661f\u79d1\u6280\u80a1\u4efd\u6709\u9650\u516c\u53f8"
SUMMARY = "\u672c\u62a5\u544a\u671f\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf"
SCOPE = "\u5408\u5e76\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868"
READERS = ("pdfium", "pypdf")


def condensed(page, marker=None):
    """The summary alternates between quarter and cumulative values and their own percent changes."""
    lines = page.splitlines()
    start = [i for i, s in enumerate(lines) if norm(s) == SHARE]
    require(len(start) == 1, "Missing or repeated summary caption")
    first = start[0]
    prefix = norm("".join(lines[:first]))
    require(prefix.count(SUMMARY) == 1 and (not marker or marker in prefix.split(SUMMARY)[0]),
            "Different period or correction label")
    stop = next((i for i in range(first+1, len(lines)) if "\u6263\u9664" in norm(lines[i])), None)
    require(stop is not None and first+2 < stop <= first+9 and norm(lines[first+1]) == "(\u5143)",
            "No bounded yuan-denominated row")
    values = [n for s in lines[first+2:stop] for n in signed(s)]
    require(len(values) == 2 and sum(norm(s).count("%") for s in lines[first+2:stop]) == 2,
            "Missing quarter or cumulative value")
    return values


def statement(heading, page, stem):
    require(SCOPE in norm(heading) and ISSUER in norm(heading), "Wrong issuer or missing YTD heading")
    column = interval(heading, Q[0], PERIOD)
    row = parent_line(page, stem, 2, column)
    require(column == 0 and len(row["cells"]) == 2, "Different ownership columns")
    return row["cells"]


def verify_text(pages):
    require(len(pages) == 11, "Incomplete issuer notice")
    first, last = norm(pages[0]), norm(pages[9] + pages[10])
    require("\u8bc1\u5238\u4ee3\u7801:002132" in first and "\u5173\u4e8e\u5bf92014\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u66f4\u6b63\u7684\u516c\u544a" in first
            and ISSUER in first and "\u5bf92012\u5e74\u5ea6\u30012013\u5e74\u5ea6\u76f8\u5173\u8d22\u52a1\u6570\u636e\u8fdb\u884c\u4e86\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u5904\u7406" in first
            and "2014\u5e7410\u670828\u65e5\u5df2\u62ab\u9732\u7684\u300a2014\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u300b" in first
            and "\u520a\u767b\u4e8e2015\u5e743\u670823\u65e5\u7684\u5de8\u6f6e\u8d44\u8baf\u7f51" in last
            and ISSUER + "\u8463\u4e8b\u4f1a2015\u5e743\u670823\u65e5" in last,
            "Missing specific correction, original or public date")
    require("\u56db\u3001\u8d22\u52a1\u62a5\u8868\u539f\u62ab\u9732\u4e3a:" in norm(pages[3]) and "\u66f4\u6b63\u540e:" in norm(pages[6]),
            "Indistinguishable before and after tables")
    result = []
    for i, marker in enumerate(("\u539f\u62ab\u9732\u4e3a:", "\u66f4\u6b63\u540e:")):
        quarter, ytd = condensed(pages[i], marker)
        page = pages[5+3*i]
        require(norm(page).count(SCOPE) == 1, "Ambiguous YTD table")
        table = statement(page, page, "1200730163")
        require(table[0] == amount(ytd), "Issuer notice summary and consolidated statement differ")
        result.append((quarter, ytd, table[1]))
    return result


def compare(pair):
    old, new = pair
    require(old[1] != new[1], "Expected two distinct signed amounts")
    return dict(values=[[amount(a), amount(b), c] for a, b, c in pair],
                ytd_increased=new[1] > old[1], same_sign=new[1]*old[1] > 0,
                quarter_changed=new[0] != old[0], prior_changed=new[2] != old[2])


def retained_directory(root):
    data, receipt = read_page(root, params(*Q, 1), None)
    require(receipt == PAGE and data["totalAnnouncement"] == len(data["announcements"]) == 16,
            "Unverified public directory")
    rows = [publication(row, *Q) for row in data["announcements"]]
    require(pin(rows) == TITLES and all(r[7] == "dated" for r in rows), "Different issuer inventory")
    chosen = [r for r in rows if r[1] in (LETTER, SHORT, NEW)]
    require(len(chosen) == 3 and all(r[6] == DAYS[1] for r in chosen)
            and pin(sorted(r[:5] for r in chosen if r[1] != LETTER)) == OVERLAP
            and any(r[1] == LETTER and r[2] == "\u5173\u4e8e\u5bf92014\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u66f4\u6b63\u7684\u516c\u544a" for r in chosen),
            "Different dates or issuing entity")
    return pin(chosen)


def notice(base, *, save=False):
    root = base / FOLDER
    selected = retained_directory(root)
    file, version = resolve(LETTER, [root])
    document = observation(file, version)
    require(version == NOTICE and 0 < document[2] <= 4*2**20
            and json.loads((root / "ledger.json").read_bytes()) == {LETTER: document}, "Changed notice receipt")
    data, proof = cached(file, version, base.parent / "takeover-20261224" / "filing-readers30" / "q3notice62")
    require(proof == NATIVE and not any(data["issues"].values()), "Different letter reading")
    left, right = [verify_text(data["pages"][name]) for name in READERS]
    require(left == right, "Readers disagree")
    record = dict(host="quantitative", inventory=[PAGE, TITLES, selected, OVERLAP], notice=document,
                  text=proof, publication=list(DAYS), reason="2012_2013_accounting_errors",
                  **compare(left), **SAFETY)
    if save:
        persist(root / "notice", record)
    return record
