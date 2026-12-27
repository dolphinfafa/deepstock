"""Audit eight earlier issuer outlooks and the exact next fiscal quarter without scoring, outcomes or consensus."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
import json
import re
import unicodedata

from deepstock.research.provenance import text_sha256
from scripts.capture_sec_prior_releases import FOLDER, PLAN, PRIMARY, SAFETY, copies, locked, pin, preserve, require
from scripts.report_sec_eps_comparisons import shown
from scripts.report_sec_prior_outlook_calendar import (
    CASES, OUTPUT, SOURCE, TIMING, calendar, metadata, timed,
)
from scripts.report_sec_source_pilot import DOCS


RELEASES = "e0cd0c0afa4201405666352d55585f8fe23d995c3621fed323417aace9c12b0e"
TABLE = "0842a8ecea8e021c4454ed90de7b5f77f4e343980885edb7c8dcabedd7787aaf"
ANNOTATIONS = DOCS / "us-prior-outlook-20261227.csv"
BOUNDS = ("revenue_low_usd_million", "revenue_high_usd_million", "gaap_eps_usd",
          "adjusted_eps_low_usd", "adjusted_eps_high_usd")
CONDITIONS = ("midpoint", "annual_only", "annual_only", "annual_only", "annual_only",
              "revenue_margins", "also_annual", "none_in_release")
# Hand-checked numeric and label anchors for the eight prior source pages. No target-period figures.
TOPICS = {
    65: (r"businessoutlook", r"firstquarterof2024", r"q12024gaapnon-gaap", r"revenue\$12\.2-13\.2billion",
         r"intel-diluted\$\(0\.25\)\$0\.13", r"mid-pointoftherevenuerange"),
    95: (r"2024full-yearoutlook", r"full-year2024reportedeps", r"\$6\.45to\$6\.60",
         r"\$7\.00to\$7\.15onanadjustedbasis"),
    120: (r"2024financialguidance", r"fiscal2024guidance", r"revenue\$2,840\$2,900",
          r"dilutedadjustedeps\$6\.30\$6\.60"),
    121: (r"lookingahead", r"coreearningspershare", r"\$4\.25to\$4\.65in2024"),
    124: (r"financialoutlook", r"fiscal2024adjustedebitda", r"adjustedeps[^\d]{0,6}\$7\.80to\$8\.10"),
    129: (r"financialoutlook", r"secondquarterof2024", r"revenuebetween\$1\.62billionto\$1\.65billion",
          r"non-gaapgrossmargin", r"non-gaapoperatingmargin"),
    186: (r"financialoutlook", r"thirdquarteroffiscal2025", r"october31,2024", r"q3fy25", r"fullyearfy25",
          r"totalrevenue\$979\.2-\$984\.7million", r"\$3,890\.0-\$3,902\.2million",
          r"non-gaapnetincomepershare", r"diluted\$0\.80-\$0\.81", r"\$3\.61-\$3\.65"),
    188: (r"applereportsthirdquarterresults", r"fiscal2024thirdquarterendedjune29,2024"),
}


def normalized(text):
    value = unicodedata.normalize("NFKC", text).lower()
    return re.sub(r"\s+", "", value.translate(str.maketrans({"\u2212": "-", "\u2013": "-", "\u2014": "-"})))


def visible(html):
    """Check each printed node, including tail text after an invisible tag."""
    from lxml import etree
    doc = etree.HTML(html.encode("utf-8"), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
    runs = []
    for node in doc.xpath("//text()"):
        parent = node.getparent()
        owner = parent.getparent() if node.is_tail else parent
        if owner is not None and shown(owner):
            runs.append(str(node))
    return normalized(" ".join(runs))


def anchors(i, printed):
    cursor, offsets = 0, []
    for pattern in TOPICS[i]:
        hit = re.compile(pattern).search(printed, cursor)
        require(hit is not None, f"Original release {i} missing anchor {len(offsets)}")
        offsets.append([hit.start(), hit.end()])
        cursor = hit.end()
    if i == 188:
        require(not re.search(r"outlook|guidance|fourthquarter|nextquarter", printed), "Review Apple outlook")
    return offsets


def quarter(label):
    require(bool(re.fullmatch(r"20[0-9]{2}Q[1-4]", label)), "Invalid fiscal quarter")
    return int(label[:4]) * 4 + int(label[-1])


def periods(item, submissions, cutoff):
    """Use the consecutive periodic metadata only as a fiscal cross-check, never as guidance."""
    first, last = item["prior_end"], item["target_end"]
    a, b = date.fromisoformat(first), date.fromisoformat(last)
    require(quarter(item["target_fiscal"]) == quarter(item["prior_fiscal"]) + 1 and 75 <= (b-a).days <= 100,
            "Nonconsecutive fiscal quarters")
    candidates = sorted((r for r in submissions if r["form"] in ("10-Q", "10-K", "10-Q/A", "10-K/A")
                         and first <= r["period"] <= last), key=lambda r: r["period"])
    require(len(candidates) == 2 and [x["period"] for x in candidates] == [first, last],
            "Missing or amended fiscal reference")
    for label, r in zip((item["prior_fiscal"], item["target_fiscal"]), candidates, strict=True):
        require(r["form"] == ("10-K" if label.endswith("Q4") else "10-Q") and r["cik"] == int(item["cik"])
                and datetime.fromisoformat(r["accepted"]) < cutoff, "Wrong issuer, form or later report")
    require(candidates[0]["filed"] < last and first < item["filed"] < last,
            "Earlier release does not precede current period end")
    return [r["accession"] for r in candidates]


def fields(i, item):
    values = [Decimal(item[k]) if item[k] else None for k in BOUNDS]
    revenue = values[:2]
    gaap = values[2]
    adjusted = values[3:]
    require(all(v is None or v.is_finite() for v in values), "Invalid bound")
    for pair in (revenue, adjusted):
        require(pair == [None, None] or None not in pair and pair[0] <= pair[1], "Partial or reversed interval")
    require(item["condition"] == CONDITIONS[CASES.index(i)], "Different outlook scope")
    if i == 65:
        require(revenue == [12200, 13200] and gaap == Decimal("-0.25") and adjusted == [Decimal("0.13")] * 2,
                "Different midpoint, signed GAAP EPS or adjustment")
    elif i == 129:
        require(revenue == [1620, 1650] and all(v is None for v in values[2:]), "Margin substituted for EPS")
    elif i == 186:
        require(revenue == [Decimal("979.2"), Decimal("984.7")] and gaap is None
                and adjusted == [Decimal("0.80"), Decimal("0.81")], "Changed quarter or non-GAAP basis")
    else:
        require(all(v is None for v in values), "Annual, historical or implied amount used for the next quarter")
    return dict(revenue=revenue[0] is not None, gaap=gaap is not None, adjusted=adjusted[0] is not None)


def inspect(rows):
    documents = copies()
    earlier = locked(FOLDER / "evidence", RELEASES)
    require(earlier == dict(source=PRIMARY, plan=PLAN, records=[v for _, v in documents], **SAFETY),
            "Different earlier receipts")
    history = calendar()
    original = locked(OUTPUT / "timely-reconciliation", TIMING)["records"]
    saved = metadata({r["cik"] for r in original})
    mode = json.loads((SOURCE / "calibration.json").read_bytes())["mode"]
    notices = []
    for i, item, (html, receipt), window in zip(CASES, rows, documents, history["records"], strict=True):
        event = original[i]
        decision = event["intersection"]
        source = receipt["request"]
        identity = int(item["cik"])
        after = datetime.fromisoformat(decision["cutoff"])
        require(int(item["index"]) == window["i"] == source["i"] == i and event["cik"] == identity == source["cik"]
                and item["accession"] == source["accession"] and source["filed"] == item["filed"]
                and item["source"] == source["url"] and window["target"] == item["target_end"] == decision["end"]
                and datetime.fromisoformat(receipt["observed"]) > after, "Changed issuer, earlier filing or receipt")
        found = [k for k in window["calendar"] if k["eligible"]]
        require(len(found) == 1 and found[0]["row"]["accession"] == source["accession"]
                and found[0]["usable_clock"], "Missing eligible prior announcement")
        refs = [timed(v, identity, mode) for v in saved[str(identity)] if v["form"].startswith("10-")]
        reports = periods(item, refs, after)
        text = visible(html)
        day = date.fromisoformat(item["prior_end"])
        months = ("january", "february", "march", "april", "may", "june", "july", "august", "september",
                  "october", "november", "december")
        month = months[day.month - 1]
        require(normalized(item["issuer"]) in text[:1000] and any(
                f"{m}{day.day},{day.year}" in text for m in (month, month[:3])), "Missing issuer or earlier period")
        marks = anchors(i, text)
        notices.append(dict(i=i, source=pin(receipt), earlier=pin(window), late=True, tags=fields(i, item),
                            condition=item["condition"], annotation=pin(item), tier=decision["tier"],
                            positions=marks, document=sha256(text.encode("utf-8")).hexdigest(), fiscal=reports))
    return dict(source=RELEASES, table=TABLE, records=notices, current_results_compared=False,
                independent_consensus=False, **SAFETY)


def report(table=ANNOTATIONS, *, save=False):
    require(text_sha256(table) == TABLE, "Changed prior outlook table")
    with table.open(encoding="ascii", newline="") as stream:
        data = inspect(list(csv.DictReader(stream)))
    rows = data["records"]
    counts = {name: [r["i"] for r in rows if r["tags"][name]] for name in ("revenue", "gaap", "adjusted")}
    return dict(proof=preserve(FOLDER, "outlook", data, save=save), cases=len(rows), indices=counts,
                late=sum(r["late"] for r in rows), groups=Counter(r["condition"] for r in rows), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
