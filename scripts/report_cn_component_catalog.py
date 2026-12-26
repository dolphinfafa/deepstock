"""Check the complete issuer-period request set and dated document inventory for each C1 component."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
import gzip
import json
from pathlib import Path
import re

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.capture_cn_statement_versions import EXTRA
from scripts.cn_issuer_directory import catalog, inspect, metadata
from scripts.cn_public_reports import collect
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_historical_disclosures import ADDITIONS
from scripts.report_cn_interim_comparisons import check_entry, full_report, naming, norm, pinned
from scripts.report_cn_release_dates import LATE
from scripts.report_cn_statement_evidence import require
from scripts.report_cn_vintage_bridge import EVIDENCE

PRIMARY = "7ede2f9b2dd711096c788d7b8ae635b9a55f10199d8054f6b9b359f7aec2a951"
WHOLE = "3bc7ece3b5355779e07d1a9155270b240f1ae159e39e9e22c79a379d03461d1d"
LOOKUP = "1fa5a3d2bb3d38722df4c99cde79db05491ec88aa2da08972a1e3427cdc388fa"
CATALOG = "580c8c41f305a48ede169a921f572cc22de768ce9d68f2d9607a315d6b98f59f"
DOCUMENTS = "cn-component-evidence-20261226"
INVENTORY = "79430ed369c5eae0de21a8e47be3d18dafada34d2c4ed4a921e34c2d53ee266a"
CATEGORIES = "category_ndbg_szsh;category_bndbg_szsh;category_yjdbg_szsh;category_sjdbg_szsh;"
CASES = ("strict", "prior_original", "prior_comparison", "same_amount")
SPECIAL_TITLES = {
    ("000758", "59854953.pdf"): ("2O11\u5e74\u534a\u5e74\u5ea6\u62a5\u544a", "20110630"),
    ("000758", "61511209.pdf"): ("2O12\u5e74\u534a\u5e74\u5ea6\u62a5\u544a", "20120630"),
    ("600319", "1208605930.pdf"): ("600319_2020\u5e74_\u4e09\u5b63\u5ea6\u62a5\u544a", "20200930"),
    ("601636", "1208636549.pdf"): ("2020\u5e74_\u4e09\u5b63\u5ea6\u62a5\u544a", "20200930"),
    ("000821", "1207844590.pdf"): ("2019\u5e74\u5e74\u5ea6\u62a5\u544a(\u66f4\u65b0\u540e)(\u5df2\u53d6\u6d88)", "20191231"),
}
SUPPLEMENTARY = {
    "finalpage/2019-07-18/1206457842.PDF": ("002450", "20190331", "correction"),
    "finalpage/2015-05-14/1201012577.PDF": ("603227", "20150331", "listing"),
    "finalpage/2020-06-29/1207961098.PDF": ("600734", "20200331", "correction"),
    "finalpage/2018-09-13/1205431519.PDF": ("600881", "20180630", "supplement"),
}
UNFILTERED = (("002450", "20190718", "20190718"), ("603227", "20150514", "20150514"),
              ("600734", "20200625", "20200625"), ("600734", "20200618", "20200630"))


def selected(target, key):
    raw = (target / "review" / (key + ".json.gz")).read_bytes()
    review = json.loads(gzip.decompress(raw))
    require(pin(review) == key, "Changed arithmetic evidence")
    return [r for r in review["records"] if r["category"] in CASES]


def terms(rows, categories):
    items = defaultdict(set)
    for r in rows:
        if r["category"] not in categories:
            continue
        for _, period, day, token, source, _ in r["terms"]:
            if source == "prior_comparison":
                continue
            code = exchange_symbol(r["c"], day)[:6]
            require(period < day < r["cut"] <= "20201231" and len(token) == 64, "Wrong component date or amount")
            items[code, period, day, token].add(r["cut"])
    lookup = defaultdict(list)
    for (code, period, day, token), cutoffs in sorted(items.items()):
        lookup[code].append([period, day, token, sorted(cutoffs)])
    return dict(lookup)


def spans(code, items):
    first = min(date.fromisoformat(p) for p, *_ in items) + timedelta(days=1)
    lo = max("20100101", first.strftime("%Y%m%d"))
    hi = max(max(cuts) for *_, cuts in items)
    if code != "000022":
        return [(code, lo, hi)]
    require(lo < "20181226" <= hi, "Outside the first historical-code range")
    return [(code, lo, "20181225"), ("001872", "20181226", hi)]


def fits(entry, period):
    code, path, raw = entry[:3]
    title = norm(raw)
    key = code, path.split("/")[-1].lower()
    if key in SPECIAL_TITLES:
        expected, expected_period = SPECIAL_TITLES[key]
        require(title == expected, "Changed special report title")
        return period == expected_period
    if full_report(title, period):
        return True
    prefix = title.find(period[:4])
    return (0 < prefix <= 18 and full_report(title[prefix:], period)
            and not re.search("\u5173\u4e8e|\u8463\u4e8b|\u76d1\u4e8b|\u610f\u89c1|\u6458\u8981|\u53d6\u6d88.*\u516c\u544a", title[:prefix]))


def directories(base):
    target, root = base / EXTRA.name, base / DOCUMENTS
    rows = selected(target, PRIMARY)
    require(rows == selected(target, WHOLE), "Scope changed on expansion")
    lookup = terms(rows, CASES)
    require(pin(lookup) == LOOKUP, "Wrong issuer components or cutoff dates")
    expected = pinned(root / ("index-" + CATALOG + ".json"), CATALOG)
    history, refs, organizations = {}, {}, {}
    group = catalog(root)
    scripts = []
    for code, keys in lookup.items():
        entries = []
        for issuer, lo, hi in spans(code, keys):
            documents, pages = inspect(group, issuer, lo, hi, CATEGORIES)
            refs.update(pages)
            for r in documents:
                require(organizations.setdefault(issuer, r[5]) == r[5], "Ambiguous issuer")
                if metadata(r[:4]):
                    scripts.append(r[:5])
                else:
                    entries.append(r[:5])
        history[code] = entries
    require(history == expected, "Unverified historical announcements")
    additional = {}
    for code, lo, hi in UNFILTERED:
        documents, pages = inspect(group, code, lo, hi, "")
        refs.update(pages)
        for r in documents:
            require(organizations[code] == r[5], "Wrong issuer on supplemental query")
            if r[1] in SUPPLEMENTARY:
                additional[r[1]] = r[:5]
        if code == "600734" and lo == hi:
            require(not documents, "Expected missing disclosure date")
    require(len(scripts) == 2 and len(refs) == sum(len(v) for v in group.values()), "Different directory scope")
    for records in history.values():
        for r in records:
            if r[1] in SUPPLEMENTARY:
                additional[r[1]] = r
    require(additional.keys() == SUPPLEMENTARY.keys() and
            all(r[0] == SUPPLEMENTARY[p][0] for p, r in additional.items()), "Missing special publications")
    return rows, lookup, history, additional, refs

ORDER = "c9406399bedc99287790b3f3bcc8f3e53b6d74fa30125fa000cbb9b988e32f17"
PAGES = "c4692d0eea92fd945144ae4f0dad5f182a92625023ed3f46066250bdad845f18"
ADDITIONAL = "ef193bf43dba3bbb51dc463d80b47649e62c9bec83308b112102e27b931c8d6b"


def qualify(entry, code, period, cut):
    day = check_entry(entry[:4], entry[0])
    expected = "001872" if code == "000022" and day >= "20181226" else code
    require(entry[0] == expected, "Cross-issuer document")
    return period < day < cut and fits(entry, period)


def plan(base):
    rows, lookup, history, extra, refs = directories(base)
    require(pin(refs) == PAGES and pin(extra) == ADDITIONAL, "Different original directory pages")
    by_key, primary = {}, terms(rows, CASES[:3])
    amounts = {}
    for c in sorted(lookup, key=lambda code: (code not in primary, code)):
        for period, d, value, cuts in lookup[c]:
            versions = [r for r in history[c] if qualify(r, c, period, max(cuts))]
            versions.sort(key=lambda r: (r[3], r[1]))
            by_key[c, period, d, value] = versions
            for r in versions:
                require(amounts.setdefault(r[1], r) == r, "Inconsistent document metadata")
    for k, r in extra.items():
        require(k not in amounts and k == r[1], "Repeated supplementary document")
        amounts[k] = r
    require(all(k in amounts for k in (
        "finalpage/2011-10-29/60133792.PDF",
        "finalpage/2020-04-29/1207671444.PDF",
        "finalpage/2018-04-12/1204616257.PDF",
        "finalpage/2020-06-29/1207961100.PDF")), "Missing next-period or corrective evidence")
    requested = list(amounts)
    same = Counter(sum(check_entry(r[:4], r[0]) == key[2] for r in v) for key, v in by_key.items())
    counts = dict(issuers=len(lookup), months=len(rows), components=len(by_key), directory=sum(map(len, history.values())),
                  documents=len(requested), statuses=Counter(naming(r) for r in amounts.values()),
                  kb=sum(r[4] for r in amounts.values()), matches=same, order=pin(requested),
                  receipts=PAGES, extra=ADDITIONAL)
    require(counts["order"] == ORDER and len(rows) == 4546 and len(by_key) == 2637, "Changed reading list")
    return counts, rows, by_key, amounts


def roots(base):
    return [base / EVIDENCE.name, base / ADDITIONS.name, base / LATE]


def report(base, *, fetch=False):
    counts, _, _, wanted = plan(base)
    inv = collect(list(wanted), base / DOCUMENTS, roots(base), "components", fetch=fetch)
    require(inv == INVENTORY, "Different component document receipts")
    return dict(counts, inventory=inv, holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=EXTRA.parent)
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, fetch=args.fetch), sort_keys=True))
