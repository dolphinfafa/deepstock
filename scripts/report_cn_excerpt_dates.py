"""Compare only the later issuer notices for 000587 FY2019 and 002291 H1 2020."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path

import httpx

from scripts.capture_cn_advanced_documents import _command_lock, Bounded, refusal, retrieve, observation
from scripts.cn_listing_directory import params, publication, read_page
from scripts.cn_prior_text import extract
from scripts.report_cn_excerpt_fields import (
    DEFAULT, FOLDER, LINES, SUBLINES, SAFETY, amount, cells, compact, load, period_head, persist, pin, plain,
    published_totals, require, resolve, stores,
)
from scripts.report_cn_excerpt_witnesses import ANNUAL, ORIGINAL, FIELDS, SUMMARY, PENDING, SUBDIR
from scripts.report_cn_later_releases import read_original

REGION = "cn-issuer-updates-20261228"
Q = ("002291", "9900007969", "20201028", "20201028")
PAGE = "a0aa68d10f0417506217af21b82a0ac2e634b64329fbbdbe0b46e0a2b37607fa"
TITLES = "565f0675695a8bfcb52f2382917c26e80561a10f179ef8db44e24dd4d55797e3"
CORRECTION = "finalpage/2020-10-28/1208626649.PDF"
UPDATE = "finalpage/2020-10-28/1208626650.PDF"
RETAINED = "e4e131fe7de4320df6e276c649ed12a6d353078b6bea180acce0bfeb8f12e3aa"
AMENDMENT = "finalpage/2020-06-17/1207932272.PDF"
LETTER = "48e1dee210d6251dbfc388bba80fa71c7385d7ac9a391c722451be99a7720284"
REVISED = "finalpage/2020-06-17/1207932263.PDF"
REPORT = "2789bc54070c706263229e352b25b35ba969d7f86fd4dab0225174a5c0a90c31"


def listing(base):
    """One completed, retained issuer-day. No live directory query on replay."""
    body, receipt = read_page(base / REGION, params(*Q, 1), None)
    papers = [publication(x, *Q) for x in body["announcements"]]
    require(receipt == PAGE and pin(papers) == TITLES and len(papers) == body["totalAnnouncement"] == 5,
            "Different 002291 directory")
    records = {r[1]: r for r in papers}
    require(records[CORRECTION][2] == "\u5173\u4e8e2020\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u7684\u66f4\u6b63\u516c\u544a"
            and records[UPDATE][2] == "2020\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\uff08\u66f4\u65b0\u540e\uff09", "Unexpected October update")
    return records


def notice_file(base, *, fetch=False):
    records = listing(base)
    repo = base / REGION
    prior = [p for p in stores(base) if p != repo]
    earlier = resolve(UPDATE, prior)
    require(earlier and earlier[1] == RETAINED and not resolve(CORRECTION, prior), "Wrong previous capture")
    original = resolve(CORRECTION, [repo])
    if fetch and not original:
        with _command_lock(repo, "dated-notice") as owned:
            require(owned and not (repo / "refused.json").exists(), "Busy or refused archive")
            with httpx.Client(follow_redirects=False, event_hooks={"response": [lambda r: refusal(repo, r)]}) as client:
                retrieve(Bounded(client, 4 * 2**20), CORRECTION, repo)
        original = resolve(CORRECTION, [repo])
    require(original and records[CORRECTION][-2:] == ["20201028", "dated"]
            and 0 < original[0].stat().st_size <= 4 * 2**20, "Unverified October notice")
    return original, records[CORRECTION]


def before_after(page, quarter):
    title = "\u7b2c\u4e00\u5b63\u5ea6\u7b2c\u4e8c\u5b63\u5ea6\u7b2c\u4e09\u5b63\u5ea6\u7b2c\u56db\u5b63\u5ea6" if quarter else "2019\u5e742018\u5e74\u672c\u5e74\u6bd4\u4e0a\u5e74\u589e\u51cf2017\u5e74"
    period_head(compact(page), ["\u66f4\u6b63\u524d:", title, "\u66f4\u6b63\u540e:", title])
    lines = [plain(x).strip() for x in page.splitlines()]
    if quarter:
        boundary = [i for i, t in enumerate(lines) if "\u5883\u5916\u8d44\u4ea7\u5360\u516c\u53f8\u51c0\u8d44\u4ea7\u7684\u6bd4\u91cd\u201d\u6709\u8bef" in compact(t)]
        require(len(boundary) == 1, "Missing end of corrected quarterly section")
        lines = lines[:boundary[0]]
    starts = [i for i, x in enumerate(lines) if compact(x) in {"\u66f4\u6b63\u524d:", "\u66f4\u6b63\u540e:"}]
    require(len(starts) == 2, "Ambiguous amendment tables")
    parts = ["\n".join(lines[start:end]) for start, end in zip(starts, [starts[-1], len(lines)], strict=True)]
    return [[cells(p, lab if quarter else lab+"(\u5143)", "MMMM" if quarter else "MM%M")
             for lab in SUBLINES] for p in parts]


def additions(year, quarters):
    require(len(year) == len(quarters) == 4 and all(len(x) == 4 for x in year+quarters),
            "Missing correction rows")
    return {name: [amount(y[0]), pin(q), amount(sum(q))] for name, y, q in zip(LINES, year, quarters, strict=True)}


def issuer_sentence(pages):
    first = compact(pages[0])
    period_head(first, ["\u80a1\u7968\u4ee3\u7801:000587", "\u516c\u544a\u7f16\u53f7:2020-67", "\u91d1\u6d32\u6148\u822a\u96c6\u56e2\u80a1\u4efd\u6709\u9650\u516c\u53f8\u5173\u4e8e2019\u5e74\u5e74\u5ea6\u62a5\u544a\u7684\u66f4\u6b63\u516c\u544a",
                        "\u4e8e2020\u5e744\u670830\u65e5\u5728\u516c\u53f8\u6307\u5b9a\u7684\u4fe1\u606f\u62ab\u9732\u5a92\u4f53", "\u5de8\u6f6e\u8d44\u8baf\u7f51\u4e0a\u62ab\u9732\u4e86\u300a2019\u5e74\u5ea6\u62a5\u544a\u300b"])
    period_head(compact(pages[1]), ["\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6307\u6807", "\u7b2c\u56db\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6307\u6807", "\u6709\u8bef"])
    text = compact("".join(pages))
    require("2020\u5e74\u7b2c\u4e00\u5b63\u5ea6" not in text and "2020\u5e74\u4e00\u5b63\u5ea6" not in text, "Review another periodic reference")
    return dict(issuer="000587", period="20191231", cited="20200430", published="20200617",
                covers_first_quarter=False)


def verify_notice(pages, first, later):
    claim = issuer_sentence(pages)
    y, z = before_after(pages[1], False)
    q, r = before_after(pages[2], True)
    for total, items, expected in ((y, q, first), (z, r, later)):
        require(additions(total, items) == {k: [v["annual"], v["four"], v["sum"]] for k, v in expected.items()},
                "Correction differs from full report")
    change = {name: dict(annual=a[0] != b[0], changed=[n+1 for n, (l, v) in enumerate(zip(c, d, strict=True))
                                                       if l != v])
              for name, a, b, c, d in zip(LINES, y, z, q, r, strict=True)}
    require(all(v["equal"] for v in later.values()) and not first["parent"]["equal"], "Changed revision evidence")
    return dict(claim=claim, changes=change, tables=pin([y, z, q, r]))


def annual_updates(base):
    papers, refs = {}, {}
    roots = stores(base)
    for p, sha in ((ANNUAL, ORIGINAL), (REVISED, REPORT), (AMENDMENT, LETTER)):
        v, tag = read_original(base, roots, p, sha)
        require(v["source"] == sha, "Different annual original")
        papers[p] = v["pages"]
        refs[p] = [sha, tag]
    result = []
    earlier = load(base / FOLDER / "fields", FIELDS)["records"][SUMMARY]
    for reader in ("pdfium", "pypdf"):
        tables = []
        for path in (ANNUAL, REVISED):
            pages = papers[path][reader]
            period_head(compact(pages[6]), ["\u91d1\u6d32\u6148\u822a\u96c6\u56e2\u80a1\u4efd\u6709\u9650\u516c\u53f8", "2019\u5e74\u5e74\u5ea6\u62a5\u544a\u5168\u6587", "\u516d\u3001\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e\u548c\u8d22\u52a1\u6307\u6807",
                                            "2019\u5e742018\u5e74\u672c\u5e74\u6bd4\u4e0a\u5e74\u589e\u51cf2017\u5e74"])
            period_head(compact(pages[7]), ["\u516b\u3001\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6307\u6807", "\u5355\u4f4d:\u5143"])
            tables.append(published_totals(pages[6], pages[7], full=True))
        require(tables[0] == earlier["quarters"], "Different original excerpt")
        link = verify_notice(papers[AMENDMENT][reader], *tables)
        result.append(dict(**link, authors=refs, full=tables))
    require(result[0] == result[1], "Different annual amendment readings")
    return result[0]


def half_year(pages):
    require(len(pages) == 5, "Unexpected issuer notice")
    period_head(compact(pages[0]), ["\u8bc1\u5238\u4ee3\u7801:002291", "\u516c\u544a\u7f16\u53f7:2020-094",
                                    "\u661f\u671f\u516d\u80a1\u4efd\u6709\u9650\u516c\u53f8\u5173\u4e8e2020\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u7684\u66f4\u6b63\u516c\u544a",
                                    "\u4e8e2020\u5e748\u670831\u65e5\u5728\u5de8\u6f6e\u8d44\u8baf\u7f51", "\u4e0a\u62ab\u9732\u4e86\u516c\u53f8\u300a2020\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u300b\u5168\u6587",
                                    "\u7b2c\u5341\u4e00\u8282\u300a\u8d22\u52a1\u62a5\u544a\u300b", "\u672c\u6b21\u66f4\u6b63\u4e0d\u4f1a\u5bf9\u516c\u53f82020\u5e74\u534a\u5e74\u5ea6\u7684\u8d22\u52a1\u72b6\u51b5\u548c\u7ecf\u8425\u4e1a\u7ee9\u9020\u6210\u5f71\u54cd"])
    require("\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6" not in compact("".join(pages)), "Review any parent amount change")
    return dict(issuer="002291", period="20200630", cited="20200831", published="20201028")


def half(base, *, save=False):
    (file, sha), record = notice_file(base)
    require(sha == "0198f74d5212ddddb49b908b90a7fb83efb139ca2115491408fee1bbc566b5e6",
            "Wrong retained notice")
    data = extract(file)
    require(pin(data) == "51a45d6f693c40e281bb97e58680ab8c5879b4e386c02335bf924cc2b85b1f56",
            "Changed native notice readings")
    a, b = [half_year(data["pages"][key]) for key in ("pdfium", "pypdf")]
    require(a == b, "Changed issuer publication claim")
    result = dict(host="quantitative", sources=[PAGE, TITLES, RETAINED], citation=CORRECTION,
                  evidence=observation(file, sha), claim=a, directory=pin(record), text=pin(data), **SAFETY)
    if save:
        persist(base / REGION / "verified", result)
    return dict(proof=pin(result), claim=a, **SAFETY)

HALF = "df5d4b085cf23e590e19ce0cb75fbcface9dcfbb3e9a5bee5239bc44e04243dc"
CHECKED = "aa34e4453f50f3ba9f83127190742267cd2932b9ab834b379c149cee01eaba06"


def claim_at(v, cutoff, notices):
    c, p = v["issuer"], v["period"]
    first = v["chronology"]["timing"][0]["date"]
    stamp = v["stamp"]
    require(first < stamp < cutoff and (datetime.strptime(first, "%Y%m%d") + timedelta(days=1)
                                       ).strftime("%Y%m%d") == stamp, "Different supplier-date question")
    notice = notices.get((c, p))
    if notice is None:
        require((c, p) == ("000587", "20200331"), "Unaccounted original date")
        return dict(cited=False, available=False, supplied=stamp, directory=first)
    require(notice["issuer"] == c and notice["period"] == p and first == notice["cited"] < notice["published"],
            "Different issuer, period or original date")
    return dict(cited=True, available=notice["published"] < cutoff, supplied=stamp, directory=first,
                posted=notice["published"])


def report(base=DEFAULT, *, save=False):
    later = annual_updates(base)
    other = load(base / REGION / "verified", HALF)
    require(other["host"] == "quantitative" and other["citation"] == CORRECTION, "Different October notice")
    prior = load(base / FOLDER / "review", CHECKED)
    absent = load(base / SUBDIR / "unresolved", PENDING)
    notices = {(r["issuer"], r["period"]): r for r in [later["claim"], other["claim"]]}
    timeline = []
    for original, checks in zip(absent["records"], prior["records"], strict=True):
        c, d = original["code"], original["cutoff"]
        require((c, d) == (checks["code"], checks["cutoff"]), "Different issuer-month order")
        if original["cause"] != "earlier_day":
            continue
        for role, term in original["terms"].items():
            item, = [v for v in checks["terms"] if v["role"] == role]
            evidence = claim_at(term, d, notices)
            require(item["matched"] and not item["same_day"]
                    and evidence["directory"] == item["excerpts"][0]["directory"]["date"],
                    "Different reported date or amount")
            timeline.append(dict(code=c, cutoff=d, role=role, **evidence))
    require(len(timeline) == 4, "Wrong number of dated claims")
    packet = dict(sources=[PENDING, CHECKED, HALF], annual=later, records=timeline, **SAFETY)
    if save:
        persist(base / REGION / "checked", packet)
    return dict(proof=pin(packet), uses=len(timeline), cited=sum(x["cited"] for x in timeline),
                available=sum(x["available"] for x in timeline), changed=later["changes"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=["server", "quantitative"])
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    operation = report if args.host == "server" else half
    print(json.dumps(operation(args.base, save=args.save), sort_keys=True))
