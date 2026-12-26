"""Replay the dated 26 earlier-report cases on both private native readings. No fallback or panel update."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import re
import unicodedata

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_statement_versions import EXTRA
from scripts.cn_contemporary_covers import identify
from scripts.cn_issuer_directory import catalog
from scripts.cn_listing_directory import window
from scripts.cn_prior_text import cached
from scripts.cn_public_reports import collect, resolve
from scripts.report_cn_component_catalog import DOCUMENTS, PRIMARY, WHOLE, roots, selected
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_native_components import figures
from scripts.report_cn_statement_evidence import require

AREA = "cn-earlier-reports-20261227"
ROWS = "9caf1ac088150a8a49f2e6dbce8a59535a57ffdd3a1020ce330a1d316f5db7b5"
CHECKS = "540629eb62636d1f31d95404f0864cd8dace1f661ab4bf175eb3b0fbc0549d69"
PATHS = "f6f0947430c5784fe2e920c03e88ed448b25e41154d6053b6bfaec279664e2af"
FIRST = "77fea3a6f11bcb94cdc704c130df34a814b4920e2a0384ea4c00a0d9f1f2ea6b"
MORE = "c9685a924a21dfade2fc0bc9c3d5722cce7a09587b67fb2066abf85740b34204"
REGISTER = "8c29037c981f53aef5b5343635c8ae848dbabd2341427f3e4c6664915fbddf7b"
NAMES = {"002052": "\u6df1\u5733\u5e02\u540c\u6d32\u7535\u5b50\u80a1\u4efd\u6709\u9650\u516c\u53f8", "000022": "\u6df1\u5733\u8d64\u6e7e\u6e2f\u822a\u80a1\u4efd\u6709\u9650\u516c\u53f8",
         "601558": "\u534e\u9510\u98ce\u7535\u79d1\u6280(\u96c6\u56e2)\u80a1\u4efd\u6709\u9650\u516c\u53f8"}
# Summary, income-statement header, parent row. All page numbers are physical and one-based.
PAGES = {
    "59223408": (5, 60, 60), "59354222": (1, 6, 6), "59724999": (5, 37, 37),
    "60092232": (1, 8, 8), "60140358": (4, 14, 15), "60818022": (6, 106, 106),
    "60872224": (1, 6, 7), "61427693": (5, 61, 62), "61440884": (5, 61, 62),
    "61701446": (1, 14, 16), "1203410306": (3, 11, 11), "1203864439": (6, 33, 33),
    "1204085770": (3, 15, 15), "1204455645": (6, 77, 77), "1204802804": (3, 14, 14),
    "1205362140": (6, 40, 40), "1205561206": (3, 18, 18),
}
WINDOWS = {
    "002052": (("20120813", "20120823"), ("20121023", "20130329"), ("20140320", "20140328"),
               ("20140814", "20140824")),
    "601558": (("20111026", "20111108"), ("20120101", "20120412"), ("20130301", "20130426")),
    "000022": (("20180420", "20180504"), ("20180824", "20180907"), ("20181024", "20181108")),
}
RELATED = {"61440885", "61440883", "61427692", "61701445", "63710485", "63710484", "63710385", "1200136727",
           "1200136715", "60811601", "62395287", "62395286", "62190438", "1204802802", "1205362141", "1205561204"}
ROW = re.compile(r"\u5f52\u5c5e\u4e8e(?:\u4e0a\u5e02\u516c\u53f8|\u6bcd\u516c\u53f8)(?:\u666e\u901a\u80a1\u80a1\u4e1c|\u6240\u6709\u8005|\u80a1\u4e1c)\u7684\u51c0\u5229\u6da6")


def originals(base):
    def scope(key):
        return [r for r in selected(base / EXTRA.name, key) if r["category"] in ("prior_original", "prior_comparison")]

    source = scope(WHOLE)
    require(pin(source) == ROWS and source == scope(PRIMARY), "Changed earnings register")
    area = base / DOCUMENTS
    data = json.loads(gzip.decompress((area / "checks" / (CHECKS + ".json.gz")).read_bytes()))
    require(pin(data) == CHECKS, "Different original review")
    observed = [r for r in data["observations"] if r["cohort"] in ("prior_original", "prior_comparison")]
    files = sorted({d[3] for r in observed for v in r["parts"].values() for d in v["releases"]})
    require(pin(files) == PATHS and len(files) == len(PAGES) and {Path(k).stem for k in files} == PAGES.keys(),
            "Different report set")
    history, issuers = {}, {}
    for batch in catalog(area).values():
        for args, org, path, _ in batch.values():
            for r in json.loads(gzip.decompress(path.read_bytes())).get("announcements") or []:
                if r["adjunctUrl"] in files:
                    code = r["secCode"]
                    val = [code, str(r["orgId"]), args["stock"], r["announcementTitle"][:34]]
                    require(val[1] == org == issuers.setdefault(code, org) and args["stock"] == code + "," + org
                            and history.setdefault(r["adjunctUrl"], val) == val, "Different public issuer")
    require(pin(history) == "7edfd9eacc86221d1a3b530311c32b0e951cdbe38ffcdd14d967af3e20a7cbee", "Different titles")
    return source, observed, {k: [history[k][0], data["documents"][k]["digest"]] for k in files}, issuers


def supplements(base, issuers):
    root = base / AREA
    directory, receipts = {}, {}
    for code, intervals in WINDOWS.items():
        for first, last in intervals:
            rows, refs, _ = window(root, code, issuers[code], first, last, None)
            receipts.update(refs)
            directory[code + "/" + first] = rows
    index = {v[1]: [v[0], v[6], v[4]] for rows in directory.values() for v in rows if Path(v[1]).stem in RELATED}
    require(pin(directory) == "e95a9d4c0a692c6f8dd82d42ea1bff8cec1fd284db90d18af9728237f374660a"
            and pin(receipts) == "7bc2d6a248d083c5f4df805a97a53231dafff51a7c21ce1ddb58ed9d782acdb7"
            and pin(index) == "510d99a550cfe3fc18d9b80783bd4029e9576e5800c8cbd01171ba2ba8bfaddc",
            "Different correction search")
    proof = collect(sorted(index), root, roots(base) + [base / DOCUMENTS], "related")
    require(proof == "9b44a0efa6e26c4800a98dfd265a82339187956db10e257b8b3d6efa0c3d0cab", "Changed supplement")
    return index, receipts


def readings(base, docs, related, refresh):
    area, root = base / DOCUMENTS, base / AREA
    paths = roots(base) + [area]
    copies, extra, pages = {}, {}, {}
    for name in sorted(set(docs) | set(related)):
        original = name in docs
        path, sha = resolve(name, paths if original else paths + [root])
        if original:
            require(sha == docs[name][1], "Changed dated disclosure")
        raw, proof = cached(path, sha, area / "early-reports" if original else root / "readings", refresh=refresh)
        require(not any(raw["issues"].values()) and len(raw["pages"]["pdfium"]) == len(raw["pages"]["pypdf"]),
                "Incomplete native readings")
        if original:
            copies[name] = proof
        else:
            extra[name] = [proof, raw["issues"]]
        pages[Path(name).stem] = raw["pages"]
    require(pin(copies) == FIRST and pin(extra) == MORE and len(pages) == 33, "Different native page readings")
    return pages


def printed(value):
    return ("-" if value < 0 else "") + f"{abs(value) // 100:,}.{abs(value) % 100:02d}"


def parent(text, count, *, summary=False):
    """Take the reviewed row in reading order, requiring the signed amount on this page."""
    raw = re.sub(r"(?<=[^\d])\s+(?=[^\d])", "", unicodedata.normalize("NFKC", text))
    label = ROW.search(raw)
    require(label is not None, "Missing parent row")
    values = [v for v, *_ in figures(raw[label.end():label.end() + 125])][:count]
    require(len(values) == count, "Short parent row")
    rest = norm(raw[label.end():]).removeprefix("(\u5143)")
    for idx, value in enumerate(values):
        if summary and idx == 1:
            rest = re.sub(r"^[+-]?[0-9,]+(?:\.[0-9]+)?%", "", rest)
        token = printed(value)
        require(rest.startswith(token), "Unverified parent column position")
        rest = rest[len(token):]
    return values


def layout(header, key, period):
    if key == "60140358":
        require("\u5408\u5e76\u5229\u6da6\u8868" in header and "\u672c\u671f\u91d1\u989d(7-9\u6708)\u4e0a\u671f\u91d1\u989d(7-9\u6708)\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)\u4e0a\u5e74\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)"
                in header, "Wrong nine-month comparison")
        return 2
    if key in {"59354222", "60872224", "60092232"}:
        require("\u5408\u5e76\u6bcd\u516c\u53f8\u5408\u5e76\u6bcd\u516c\u53f8" in header and period[:4] + ("\u5e741-9\u6708" if period.endswith("0930") else "\u5e741-3\u6708")
                in header, "Missing consolidated column")
    else:
        caption = "\u5408\u5e76\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868" if period.endswith("0930") else "\u5408\u5e76\u5229\u6da6\u8868"
        require(caption in header, "Wrong consolidated period")
    return 0


def page_values(pages, key, code, period):
    summary, heading, line = PAGES[key]
    cover = identify(pages[:2], code, period)
    names = [n for n in (1, 2) if NAMES[code] in norm(pages[n - 1])]
    require(cover["corrected"] == "exact" and cover["printed"] != "other_code" and names, "Wrong issuer or caption")
    symbols = [j for j, p in enumerate(pages[:10], 1) if re.search(r"(?<![0-9])" + code + r"(?![0-9])", norm(p))]
    head = norm(pages[heading - 1])
    col = layout(head, key, period)
    require("\u5355\u4f4d:\u5143" in head or "\u4eba\u6c11\u5e01\u5143" in head, "Wrong heading unit")
    values = parent(pages[line - 1], 4 if col == 2 else 2)
    slot = int(period.endswith("0930"))
    current = parent(pages[summary - 1], slot + 1, summary=True)[slot]
    require(values[col] == current, "Summary differs from the signed consolidated amount")
    if col == 2:
        second = [v for v, *_ in figures(pages[5])]
        require(any(second[i:i + 2] == values[2:] for i in range(len(second))), "Missing supporting net figures")
    return dict(issuer=names[0], code=symbols[0] if symbols else None, cover=cover["printed"], column=col + 1,
                pages=list(PAGES[key]), signed=[amount(v) for v in values]), values[col:]


def notice_tests(supplement, terms):
    for k, n, i, document in [("61427692", 2, 0, "61427693"), ("61440885", 2, 0, "61440884"),
                              ("61701445", 1, 1, "61701446"), ("1204802802", 3, 0, "1204802804"),
                              ("1205362141", 1, 0, "1205362140"), ("1205561204", 3, 1, "1205561206")]:
        row = parent(supplement[k][n - 1], i + 1, summary=True)
        require(row[i] == terms[document][0], "Different dated summary")
    for k, n, original, current in [("1204802802", 3, "1203410306", "1204802804"),
                                    ("1205362141", 1, "1203864439", "1205362140")]:
        row = parent(supplement[k][n - 1], 2, summary=True)
        require("\u540c\u4e00\u63a7\u5236\u4e0b\u4f01\u4e1a\u5408\u5e76" in norm(supplement[k][n - 1 if n == 3 else 1]) and row == terms[current]
                and row[1] != terms[original][0], "Changed historical comparison")
    require(terms["1205561206"][1] == terms["1204085770"][0] and "\u25a1\u662f\u221a\u5426" in norm(supplement["1205561204"][2]),
            "Different third-quarter comparison")
    half = norm(supplement["61440883"][0])
    require("\u4e0d\u5f71\u54cd\u516c\u53f8\u6240\u6709\u8005\u6743\u76ca\u3001\u5229\u6da6\u53ca\u73b0\u91d1\u6d41\u91cf" in half and "2012\u5e741~9\u6708\u7ecf\u8425\u4e1a\u7ee9\u9884\u8ba1" in half
            and terms["61427693"] == terms["61440884"], "Different half-year correction")
    require("2011\u5e74\u5ea6\u8d22\u52a1\u62a5\u8868\u7684\u4f1a\u8ba1\u5dee\u9519\u4e88\u4ee5\u66f4\u6b63" in norm(supplement["62395286"][0])
            and "2011\u5e74\u5ea6\u8d22\u52a1\u62a5\u8868" in norm(supplement["62190438"][0]), "Different later annual correction")
    rows = []
    for k, n in [("1200136715", 2), ("1200136727", 3)]:
        text = supplement[k][n - 1]
        old = terms["61701446"][0]
        start = text.index(printed(old))
        seq = [v for v, *_ in figures(text[start:start + 100])][:3]
        require(len(seq) == 3 and seq[0] == old and seq[1] < 0 and seq[0] + seq[1] == seq[2]
                and "2012\u5e74\u7b2c\u4e09\u5b63\u5ea6" in norm(text), "Different correction values")
        rows.append([amount(v) for v in seq])
    require(rows[0] == rows[1], "Disagreeing correction evidence")
    return dict(half_change=False, third_change=rows[0], restated=["20170331", "20170630"], stable=["20170930"])


def replay(row, observed, docs, amounts):
    code, cutoff = row["c"], row["cut"]
    require((code, cutoff, row["category"], row["trailing_sha256"]) ==
            (observed["c"], observed["cut"], observed["cohort"], observed["signed"]), "Different control row")
    parts = observed["parts"]
    end = parts["current"]["period"]
    prior = str(int(end[:4]) - 1)
    periods = {"current": end, "annual": prior + "1231", "interim": prior + end[4:]}
    require(end[4:] in {"0331", "0630", "0930"} and len(row["terms"]) == 3 and set(parts) == set(periods),
            "Not a three-term interim")
    values, releases = {}, {}
    issues = set(row["warnings"])
    for field, period, day, token, source, _ in row["terms"]:
        part = parts[field]
        require(field not in values and period == periods[field] and period < day < cutoff <= "20201231"
                and (period, day, token) == (part["period"], part["stamp"], part["token"]), "Wrong period or date")
        issues.update(part["issues"])
        if source == "prior_comparison":
            require(code == "601558.SH" and field == "interim" and day == "20111031" and not part["releases"]
                    and part["evidence"] == "prior_comparison" and parts["current"]["stamp"] == day,
                    "Undated or displaced comparison")
            path = parts["current"]["releases"][0][3]
            require(Path(path).stem == "60140358", "Wrong comparative source")
            values[field] = amounts["60140358"][1]
            releases[field] = [path]
        else:
            items = part["releases"]
            require(items and items[0][0] == day, "No support on original date")
            releases[field] = []
            for date, label, _, path in items:
                require(day <= date < cutoff and path[10:20].replace("-", "") == date and
                        docs[path][0] == exchange_symbol(code, date)[:6], "Wrong public issuer or cutoff")
                if label != "unmarked":
                    require(label in part["issues"], "Missing observed title warning")
                value = amounts[Path(path).stem][0]
                require(values.setdefault(field, value) == value, "Different later version")
                releases[field].append(path)
        require(type(values[field]) is int and amount(values[field]) == token, "Different signed component")
    require(amount(values["current"] + values["annual"] - values["interim"]) == observed["signed"],
            "Wrong trailing arithmetic")
    require(sorted(issues) == observed["issues"] and observed["complete"] == (not issues), "Lost earlier caution")
    followup = None
    if code == "002052.SZ" and end == "20120930":
        followup = "20140819"
    elif code == "601558.SH":
        followup = "20120411"
    require(not followup or cutoff < followup, "Re-evaluate after the later publication")
    return dict(code=code, cutoff=cutoff, signed=observed["signed"], disclosures=releases,
                later_reference=followup, issues=sorted(issues))


def measure(base, refresh=False):
    source, observed, docs, orgs = originals(base)
    other, receipts = supplements(base, orgs)
    for name, (code, day) in {"1200136715": ("002052", "20140819"), "1200136727": ("002052", "20140819"),
                               "60811601": ("601558", "20120411")}.items():
        require([v[:2] for k, v in other.items() if Path(k).stem == name] == [[code, day]], "Unexpected later date")
    pages = readings(base, docs, other, refresh)
    periods = {v[3]: p["period"] for x in observed for p in x["parts"].values() for v in p["releases"]}
    records, amounts = {}, {}
    for path, (code, _) in docs.items():
        k = Path(path).stem
        a, b = [page_values(text, k, code, periods[path]) for text in pages[k].values()]
        require(a == b, "Disagreement on issuer, column, or amount")
        records[k], amounts[k] = a
    a, b = [notice_tests({k: p[engine] for k, p in pages.items()}, amounts) for engine in ("pdfium", "pypdf")]
    require(a == b, "Disagreement on later revisions")
    cases = [replay(x, y, docs, amounts) for x, y in zip(source, observed, strict=True)]
    return dict(rows=ROWS, versions=docs, extra=other, first=FIRST, supplements=MORE, receipts=receipts, facts=records,
                notices=a, cases=cases, strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)


def report(base, refresh=False, save=False):
    packet = measure(base, refresh)
    require(pin(packet) == REGISTER, "Changed earlier evidence")
    if save:
        persist(base / AREA / "review", packet)
    cases = packet["cases"]
    return dict(proof=REGISTER, observations=len(cases), original_reports=len(packet["facts"]),
                printed_code=sum(v["code"] is not None for v in packet["facts"].values()),
                supplements=len(packet["extra"]), prior_without_warning=sum(not c["issues"] for c in cases),
                cautions=Counter(i for c in cases for i in c["issues"]), strategy_input_approved=False,
                holdout_locked=True, outcomes_examined=False, input_changes=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=EXTRA.parent)
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
