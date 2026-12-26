"""Verify the third allocation dispute and dated amendments in supplementary public statements."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
from pathlib import Path
import re

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_balances import AREA
from scripts.capture_cn_statement_versions import EXTRA
from scripts.cn_minority_directory import FOCUS, HOME, titles
from scripts.cn_prior_sample import PRIOR, open_register
from scripts.cn_prior_text import cached
from scripts.cn_public_reports import collect, resolve
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_listing_inventory import sources
from scripts.report_cn_prior_minority_join import REGISTER, SHEET
from scripts.report_cn_prior_minority_pages import SUMMARY, clean, lth_summary, row, triple
from scripts.report_cn_prior_sources import active
from scripts.report_cn_statement_evidence import require

REVIEW = "836e546c037f92c9b4eaa7c53372fc690ae09058650ca4cbe94d122ab0142c5a"
PAGES = "5ec743293911eaddd2f88246a8b6b148d12340feefd747a198c02db60cd120e6"
HISTORY = "d0629e73d6692177fe219a00f45fa2036583c33c0454f532cadbdad04a085556"
SCREEN = "5659c66b31589bb85eb877bb22e5cc0571222a661b7279142d9c0af257b1d04e"
ORDER = "c93c549a0028585485bd49f8e7d9e067157489a6ba2589d3693469162c9d8e4c"
PRINTS = "48388b5b5837e5e5f074b25dc3139a103f79989db5dee1df60ef6323d2f2871b"
PAPERS = {
    "policy": 62954263, "statements": 1201715298, "summary": 1201715299, "reply": 1202039556,
    "correction": 1202039557, "half": 1202656773, "forecast": 1202747209, "comparison": 1202796851,
    "prior": 1207044898, "annual": 1207387346, "interim": 1208277786, "short": 1208649031,
    "current": 1208649033, "notice": 1208736041, "short_update": 1208736042, "update": 1208736043,
    "opinion": 1208736044,
}
SHARES = 527802080
SUFFIX = "(\u51c0\u4e8f\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)"


def sheets(base, cache, refresh=False):
    candidates, info = titles(base)
    require((info["directory"], info["rows"], info["selected"]) == (PAGES, HISTORY, SCREEN),
            "Changed issuer history")
    lookup = {int(path.split("/")[-1].split(".")[0]): path for path in candidates}
    paths = [lookup[code] for code in PAPERS.values()]
    root = base / HOME
    require(len(lookup) == len(candidates) == 52 and pin(paths) == ORDER
            and collect(paths, root, sources(base), "minority") == PRINTS, "Different public documents")
    books, ledger = {"pdfium": {}, "pypdf": {}}, {}
    for name, path in zip(PAPERS, paths, strict=True):
        file, version = resolve(path, [root])
        book, evidence = cached(file, version, cache / "minority", refresh=refresh)
        require(not any(book["issues"].values()) and set(books) == book["pages"].keys(),
                "Incomplete supplementary statement")
        pages = book["pages"]
        size = len(pages["pdfium"])
        require(size == len(pages["pypdf"]) > 0, "Different physical pages")
        ledger[name] = [path, version, evidence, size]
        for key in books:
            books[key][name] = {i: clean(text) for i, text in enumerate(pages[key], 1)}
    return books, ledger


def statements(text, n):
    """Require signed consolidated total and both holder groups in the printed column order."""
    labels = ["\u4e94\u3001\u51c0\u5229\u6da6", "1.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6", "2.\u5c11\u6570\u80a1\u4e1c\u635f\u76ca"]
    ends = ["(\u4e00)\u6309\u7ecf\u8425\u6301\u7eed\u6027\u5206\u7c7b", "2.\u5c11\u6570\u80a1\u4e1c\u635f\u76ca", "\u516d\u3001\u5176\u4ed6\u7efc\u5408\u6536\u76ca"]
    columns = []
    for name, end in zip(labels, ends, strict=True):
        token = name + SUFFIX
        require(text.count(token) == 1 and end in text.split(token)[1], "Different ownership rows")
        columns.append(row(text.split(token)[1].split(end, 1)[0], n))
    values = [list(t) for t in zip(*columns, strict=True)]
    require(all(x == a + b for x, a, b in values), "Unbalanced consolidated amount")
    return values


def fixed_eps(values, denominator):
    """Integer ten-thousandths of CNY per share for a fixed share count sensitivity."""
    require(denominator > 0 and len(values) == 3, "Unexpected EPS basis")
    return round(Fraction(values[1] * 100, denominator))


def per_share(text):
    def read_four(s):
        require(re.fullmatch(r"(?:-?\d\.\d{4}){4}", s), "Insufficient per-share precision")
        return [int(x.replace(".", "")) for x in re.findall(r"-?\d\.\d{4}", s)]
    require(text.count("\u57fa\u672c\u6bcf\u80a1\u6536\u76ca(\u5143/\u80a1)") == 1, "Wrong per-share table")
    field = text.split("\u57fa\u672c\u6bcf\u80a1\u6536\u76ca(\u5143/\u80a1)")[1]
    require(field.count("(\u4e8c)\u7a00\u91ca\u6bcf\u80a1\u6536\u76ca(\u5143/\u80a1)") == 1, "Unverified diluted EPS heading")
    basic, rest = field.split("(\u4e8c)\u7a00\u91ca\u6bcf\u80a1\u6536\u76ca(\u5143/\u80a1)")
    diluted = re.match(r"(?:-?\d\.\d{4}){4}(?![\d.\-])", rest)
    require(diluted and read_four(basic) == read_four(diluted[0]), "Different per-share basis")
    return read_four(basic)


def interim(book, year):
    """Keep single-quarter amounts distinct from year to date, including the prior comparative."""
    old = year == 2019
    require(old or year == 2020, "Different fiscal period")
    heading = 15 if old else 14
    text = book[heading]
    columns = "".join(str(y) + period for period in ("\u5e74\u7b2c\u4e09\u5b63\u5ea6(7-9\u6708)", "\u5e74\u524d\u4e09\u5b63\u5ea6(1-9\u6708)")
                      for y in (year, year - 1))
    require(f"\u5408\u5e76\u5229\u6da6\u8868{year}\u5e741\u20149\u6708" in text and "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01" in text and columns in text,
            "Unverified year-to-date columns")
    values = statements(book[16] + (book[17] if old else ""), 4)
    eps = per_share(book[18 if old else 17])
    summary = book[3]
    require("\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b(1-9\u6708)\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b(1-9\u6708)" in summary
            and summary.count(SUMMARY) == 1, "Missing period labels on summary")
    nums = row(summary.split(SUMMARY)[1].split("\u4e0d\u9002\u7528")[0], 2)
    require(nums == [r[1] for r in values[2:]], "Different earnings in summary")
    return values, eps


def years(annual, half):
    require("\u5408\u5e76\u5229\u6da6\u88682019\u5e741\u201412\u6708\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01\u9879\u76ee\u9644\u6ce82019\u5e74\u5ea62018\u5e74\u5ea6" in annual[67] and
            "\u5408\u5e76\u5229\u6da6\u88682020\u5e741\u20146\u6708\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01\u9879\u76ee\u9644\u6ce82020\u5e74\u534a\u5e74\u5ea62019\u5e74\u534a\u5e74\u5ea6" in half[35],
            "Wrong full-year or interim duration")
    year = statements(annual[68], 2)[0]
    months = statements(half[36], 2)
    section = annual[6]
    heading = "\u7b2c\u4e00\u5b63\u5ea6(1-3\u6708\u4efd)\u7b2c\u4e8c\u5b63\u5ea6(4-6\u6708\u4efd)\u7b2c\u4e09\u5b63\u5ea6(7-9\u6708\u4efd)\u7b2c\u56db\u5b63\u5ea6(10-12\u6708\u4efd)"
    require(heading in section and "2019\u5e74\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6570\u636e" in section and
            "\u5b63\u5ea6\u6570\u636e\u4e0e\u5df2\u62ab\u9732\u5b9a\u671f\u62a5\u544a\u6570\u636e\u5dee\u5f02\u8bf4\u660e\u25a1\u9002\u7528\u221a\u4e0d\u9002\u7528" in section,
            "Different quarter order or quarterly disclosure")
    quarters = row(section.split(heading)[1].split(SUMMARY)[1].split("\u5f52\u5c5e\u4e8e")[0], 4)
    require(sum(quarters) == year[1] and sum(quarters[:2]) == months[1][1], "Quarterly parent amounts differ")
    require(all("\u80a1\u4efd\u603b\u6570527,802,080.00527,802,080.00" in s for s in (annual[156], half[101])),
            "Different reported shares")
    return year, months, quarters


def amendment(books, present, comparative):
    """The November correction changes the nonrecurring bridge. Retain both original releases."""
    notice = books["notice"]
    require("\u66f4\u6b63\u524d" in notice[1] and "\u66f4\u6b63\u540e" in notice[4] and "2020\u5e7410\u670830\u65e5" in notice[1]
            and "\u672c\u6b21\u5b63\u62a5\u66f4\u6b63\u5bf9\u516c\u53f8\u8d22\u52a1\u72b6\u51b5\u548c\u7ecf\u8425\u6210\u679c\u6ca1\u6709\u5f71\u54cd" in notice[7]
            and "\u6211\u4eec\u540c\u610f\u672c\u6b21\u5b63\u62a5\u66f4\u6b63\u4e8b\u9879" in books["opinion"][1], "Different dated amendment")
    revisions = []
    for updated in (False, True):
        full = books["update" if updated else "current"]
        short = books["short_update" if updated else "short"]
        summary = notice[5 if updated else 2]
        total = notice[7 if updated else 4]
        assets = notice[6 if updated else 4]
        current = "74,291,683.10-33,116,230.46"
        core = "-92,210,092.82-116,602,856.73" if updated else "-52,133,443.45-116,602,856.73"
        non = "151,876,722.77166,501,775.92" if updated else "111,800,073.40126,425,126.55"
        change = "49,240,622.9449,256,963.82" if updated else "9,163,973.579,180,314.45"
        require(all(SUMMARY + current in s and core in s for s in (full[3], short[2], summary))
                and all("\u5408\u8ba1" + non in s for s in (full[5], short[4], total))
                and all(change in s for s in (full[5], short[4], assets)), "Different correction columns")
        require(row(current, 2) == [present, comparative], "Different unadjusted earnings")
        base, before = row(core, 2)
        exclusions = row(non, 2)
        require(present - exclusions[1] == base, "Nonrecurring reconciliation failed")
        revisions.append([base, before, *exclusions, *row(change, 2)])
    delta = [b - a for a, b in zip(*revisions, strict=True)]
    require(delta[0] < 0 and delta[1] == 0 and delta[2:] == [-delta[0]] * 4, "Incorrect change in deductions")
    return dict(original=revisions[0], updated=revisions[1], difference=delta)


def early(books):
    """Supplement the two sign reversals with the earlier policy, interim and annual controls."""
    require("\u91c7\u7528\u8ffd\u6eaf\u8c03\u6574\u6cd5" in books["policy"][2]
            and "\u5229\u6da6\u88682012\u5e74\u4e0a\u534a\u5e74\u6570" in books["policy"][2]
            and "\u51c0\u5229\u6da61,315,128.69\u5c11\u6570\u80a1\u4e1c\u635f\u76ca-1,315,128.69" in books["policy"][2],
            "Different retrospective policy")
    brief, later = [lth_summary(books[key][3]) for key in ("summary", "comparison")]
    a, b = books["statements"], books["half"]
    require("\u5408\u5e76\u672c\u62a5\u544a\u671f\u5229\u6da6\u8868" in a[7] and "\u5408\u5e76\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868" in a[11]
            and "2016\u5e74\u534a\u5e74\u5ea6\u8d22\u52a1\u62a5\u544a" in b[1] and "\u5408\u5e76\u5229\u6da6\u8868" in b[7], "Unexpected earnings duration")
    single = triple(a[8], 2)[0]
    interim_old = triple(a[12], 2)[0]
    current_half, earlier_half = triple(b[8], 2)
    require([x + y for x, y in zip(single, earlier_half, strict=True)] == interim_old
            and brief[0] == single[1] and brief[2] == interim_old[1] and later[0] + current_half[1] == later[2],
            "Original quarterly and half-year totals disagree")
    reply, changes = books["reply"], books["correction"]
    annual = [-2961637235, 1827141167, -4788778402]
    require("2015\u5e74\u51c0\u5229\u6da6\u4e3a-29,616,372.35\u5143,\u4f46\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6\u4e3a18,271,411.67\u5143,"
            "\u5f52\u5c5e\u4e8e\u5c11\u6570\u80a1\u4e1c\u7684\u635f\u76ca\u4e3a-47,887,784.02\u5143" in reply[3] and annual[0] == sum(annual[1:])
            and "\u6570\u636e\u4e0e\u5ba1\u8ba1\u62a5\u544a\u6240\u9644\u8d22\u52a1\u62a5\u8868\u6570\u636e\u4e00\u81f4" in reply[5] and "\u5b9e\u7269\u9500\u552e\u6536\u5165" in changes[1]
            and "\u5173\u8054\u4ea4\u6613\u60c5\u51b5" in changes[2] and not any(SUMMARY in s for s in changes.values()),
            "Different annual confirmation or correction scope")
    forecast = books["forecast"][1]
    require("2015\u5e741\u67081\u65e5~2015\u5e749\u670830\u65e5" in forecast and "\u4e07\u5143519\u4e07\u5143\u57fa\u672c\u6bcf\u80a1\u6536\u76ca" in forecast
            and "\u4e07\u51432,285\u4e07\u5143\u57fa\u672c\u6bcf\u80a1\u6536\u76ca" in forecast and "2015\u5e747\u67081\u65e5~2015\u5e749\u670830\u65e5" in forecast
            and [round(Fraction(n, 1000000)) for n in (brief[2], brief[0])] == [519, 2285],
            "Different rounded forecast control")
    return dict(prior=interim_old, first_half=earlier_half, standalone=single, annual=annual, later=later,
                policy_half=131512869)


def allocation(year, months, quarters, prior, current, updated):
    first, eps = prior
    later, reprint = current
    require(updated == current, "Different aggregate earnings or per-share figures after amendment")
    for quarter, half, nine in ((first[0], months[1], first[2]), (later[1], months[1], later[3]),
                                (later[0], months[0], later[2])):
        require([x + y for x, y in zip(quarter, half, strict=True)] == nine, "Different half plus quarter")
    a, b = first[2], later[3]
    require(sum(quarters[:3]) == a[1] and quarters[2] == first[0][1] and sum(quarters) == year[1]
            and a[0] == b[0] and a[1:] == b[2:0:-1] and a[1] != b[1] and a[1] < 0 and b[1] < 0
            and b[1] - a[1] == later[1][1] - first[0][1] == first[0][2] - later[1][2],
            "Unexpected reporting basis or allocation movement")
    sensitivity = [[fixed_eps(x, SHARES) for x in (first[0], later[1], a, b)],
                   [eps[0], reprint[1], eps[2], reprint[3]]]
    computed, printed = sensitivity
    require(computed[:3] == printed[:3] and computed[3] != printed[3] == printed[2],
            "Different fixed-share consistency check")
    return dict(net=a[0], first=a, later=b, quarter_first=first[0], quarter_later=later[1],
                current=later[2], diff=b[1] - a[1], year=year, quarters=quarters, eps=sensitivity)


def interpret(books):
    a = interim(books["prior"], 2019)
    b = interim(books["current"], 2020)
    update = interim(books["update"], 2020)
    annual, months, quarters = years(books["annual"], books["interim"])
    info = allocation(annual, months, quarters, a, b, update)
    amendments = amendment(books, info["current"][1], info["later"][1])
    return dict(third=info, correction=amendments, controls=early(books))


def verify_dates(base, findings, ledger):
    earlier = open_register(base / AREA / "pages", REVIEW)
    supplier = open_register(base / AREA / "review", REGISTER)
    originals = open_register(base / EXTRA.name / "review", PRIOR)
    selected = [r for r in supplier["records"] if r["opposite"] or r["swapped"]]
    keys = [r["item"] for r in selected]
    require(pin(keys) == FOCUS and len(selected) == 13 and earlier["public"] == SHEET and
            earlier["register"] == REGISTER and earlier["controls"] == [r["item"] for r in selected if r["opposite"]],
            "Different earlier observations")
    current = findings["controls"]
    require(current["policy_half"] == earlier["deltas"]["half"] and current["later"][-1] == earlier["summary"]["rate"],
            "Earlier signed controls disagree")
    prior = open_register(base / AREA / "pages", SHEET)["paired"]
    require(prior["000912/20150930"][0] == [amount(x) for x in current["prior"]]
            and prior["000912/20160930"][0][1] == amount(current["later"][2]), "Changed income or forecast")
    third, = [r for r in selected if not r["opposite"]]
    key = third["item"]
    reference, = [r for r in originals["records"] if r["item"] == key]
    prior_day, year_day, current_day, change_day = [
        ledger[k][0][10:20].replace("-", "") for k in ("prior", "annual", "current", "notice")]
    require(key[:3] == ["600354.SH", "20190930", prior_day] and key[8] == "20200930"
            and key[4] == key[9] == current_day and prior_day < year_day < current_day < change_day < key[6]
            and change_day == ledger["update"][0][10:20].replace("-", "") and third["swapped"],
            "Changed order of publication, fiscal term or cutoff")
    values = findings["third"]
    for label, name, expected in (("prior", "first", prior_day), ("intervening", "year", year_day),
                                  ("current", "current", current_day), ("comparison", "later", current_day)):
        observed = [active(x)[:2] for x in reference[label]]
        require(observed == [(expected, amount(values[name][1]))], "Different dated net amount")
    require(third["prior"] == [amount(x) for x in values["first"]] and
            third["later"] == [amount(x) for x in values["later"]] and
            third["delta"] == amount(values["diff"]), "Different signed allocation in supplier records")
    return keys


def report(base, cache, *, save=False, refresh=False):
    books, versions = sheets(base, cache, refresh)
    first, second = [interpret(books[reader]) for reader in ("pdfium", "pypdf")]
    require(first == second, "Different dated earnings or adjustment columns")
    keys = verify_dates(base, first, versions)
    packet = dict(register=REGISTER, opposite=REVIEW, directory=PAGES, sample=keys, documents=versions,
                  public_controls=first, strategy_input_approved=False, returns_examined=False, holdout_locked=True)
    if save:
        persist(base / AREA / "pages", packet)
    return dict(proof=pin(packet), readings=pin(versions), cases=len(keys), papers=len(versions),
                pages=sum(v[3] for v in versions.values()), amendment=first["correction"]["difference"][0],
                reported_parent_change=first["third"]["diff"], fixed_share_check=first["third"]["eps"],
                strategy_input_approved=False, returns_examined=False, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.cache, save=args.save, refresh=args.refresh), sort_keys=True))
