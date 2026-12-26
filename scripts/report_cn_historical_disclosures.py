"""Verify the dated mainland disclosures for the old listings and supplemental exceptions."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import subprocess

from deepstock.data.cn_panel import Archive
from deepstock.research.portfolio.fundamentals import local_date
from scripts.capture_cn_panel_inputs import DEFAULT, reference, requests_for
from scripts.capture_cn_statement_versions import EXTRA, request, records
from scripts.report_cn_available_evidence import components, observations
from scripts.report_cn_correction_evidence import amount, pin, values
from scripts.report_cn_filing_checks import FILINGS_SHA, ISSUER_SHA, RELISTINGS, amount_digest, filing_index
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_panel_admission import verified_manifests
from scripts.report_cn_statement_evidence import GAP_SHA, URL, filings, gap_archive, read_revisions, require, verify_pdf
from scripts.report_cn_vintage_bridge import EVIDENCE, PINS, public_check, snapshot, visible

FORMER = DEFAULT.with_name("cn-former-reports-20261226")
ADDITIONS = DEFAULT.with_name("cn-doc-evidence-20261226")
# Document date, document ID, original PDF bytes on the evidence host.
PAGES = {
    "prior": ("2011-10-25", "60104892", "c68709494684ceaba4b7f29118fced64113e8e5668acabeef78ace26c8af65ba"),
    "q3": ("2011-10-31", "60140358", "4e43a11f60ea440cbcaa9a212fb9d6658bb0aa943a78a4acf4be989e09b642bb"),
    "listing": ("2012-04-13", "60824100", "91eb3a1b42408aed41a63a222afd5654c5066ea4079b54ed0f1db4f12b3a2446"),
    "q1": ("2013-04-23", "62404769", "a7e0febd0b5fdc0c6de176cd10ebb7995731e55f337a3b8669f5fb3ad732bbdd"),
    "change": ("2012-03-16", "60677453", "00c38792ed22521214e3ba89c047f30f14d4338cffd7dd11d9a0c7759e7033ed"),
}


def capture(kind, base):
    day, code, digest = PAGES[kind]
    doc = dict(source=URL + "finalpage/" + day + "/" + code + ".PDF", document_sha256=digest)
    verify_pdf(doc, base)
    return base / "pdf" / (code + ".pdf")


def page(source, number):
    """Poppler on the evidence host. Stop on an unreviewed layout or failed extraction."""
    command = ["pdftotext", "-layout", "-f", str(number), "-l", str(number), str(source), "-"]
    raw = subprocess.run(command, check=True, capture_output=True, timeout=60).stdout.decode("utf-8")
    return raw.splitlines()


def on_page(lines, expected):
    hits = {(n, v) for n, line in enumerate(lines, 1) for v in values(line) if amount(v) == expected}
    require(len(hits) == 1, "Changed or ambiguous reviewed token")
    return next(iter(hits))


def prior_ytd(header, body, number, expected):
    """Q3 tables have two three-month and two year-to-date columns. Only the fourth qualifies."""
    text = "".join("".join(header).split())
    require("\u5408\u5e76\u5229\u6da6\u8868" in text and "\u4e0a\u5e74\u5e74\u521d\u81f3\u62a5\u544a" in text
            and text.count("1-9") >= 2, "Expected consolidated YTD headings")
    joined = "".join("".join(body[number - 2:number + 1]).split())
    require("\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8" in joined and "\u7684\u51c0\u5229\u6da6" in joined,
            "Wrong parent earnings line")
    numbers = list(values(body[number - 1]))
    require(len(numbers) == 4 and numbers[3] == expected, "Wrong comparative column")
    return numbers[2], numbers[3]


def documents(former, additions):
    """Inspect the old-code comparative, the listing report, later paired tables and a revision."""
    previous = capture("prior", former)
    third = capture("q3", additions)
    listing = capture("listing", additions)
    next_q1 = capture("q1", additions)
    amendment = capture("change", additions)
    old = prior_ytd(page(previous, 13), page(previous, 14), 11, 15845683998)
    q3 = prior_ytd(page(third, 14), page(third, 15), 20, 174949381557)
    first_q1 = page(listing, 13)
    disclosure = page(next_q1, 3)
    original = list(values(first_q1[28]))
    repeated = list(values(disclosure[18]))
    require("2012" in first_q1[22] and "1-3" in first_q1[22] and "2012" in disclosure[13]
            and "2013" in disclosure[13] and len(original) == len(repeated) == 2
            and original[0] == repeated[1] == 725776040
            and on_page(page(listing, 14), amount(original[0]))[0] == 17
            and list(values(page(next_q1, 16)[21])) == repeated, "Different first-quarter figures")
    revised = page(amendment, 5)
    pair = list(values(revised[48]))
    require("2010" in revised[41] and "\u8c03\u6574\u524d" in revised[43] and "\u8c03\u6574\u540e" in revised[43]
            and pair[1:3] == [-39165848000, -38877588000], "Different adjustment sequence")
    return dict(prior=old, q3=q3, q1=(repeated[0], original[0]), change=tuple(pair[1:3]))


def originals(base, pages):
    amounts = defaultdict(dict)
    locators = []
    for row in filing_index():
        if row["category"] != "prior_listing":
            continue
        code, period, stamp = row["symbol"], row["period"], row["publication"]
        require(code in RELISTINGS and stamp < RELISTINGS[code][1] and period not in amounts[code],
                "Changed issuer, repeated period or expired listing")
        verify_pdf(row, base)
        doc = base / "pdf" / row["source"].split("/")[-1].lower()
        pos, fen = on_page(page(doc, int(row["page"])), row["amount_sha256"])
        amounts[code][period] = {stamp: {fen}}
        locators.append((code, period, stamp, row["document_sha256"], row["page"], pos, amount(fen)))
    require(len(locators) == 33 and set(amounts) == RELISTINGS.keys()
            and amounts["601268.SH"]["20110930"] == {"20111025": {pages["prior"][0]}}, "Changed prior reports")
    return amounts, pin(locators)


def prior_observation(series, cutoff, temporary):
    """Return a digest of the eligible input tuple, keeping a later comparison on its own date."""
    view = visible(series, cutoff)
    state, parts = snapshot(view)
    source = "original"
    if state != "available" and temporary is not None:
        period, stamp, value = temporary
        if stamp < cutoff and period not in view:
            view[period] = (stamp, {value})
            state, parts = snapshot(view)
            source = "contemporaneous_comparison"
    if state != "available":
        return state, None
    latest = max(parts)
    fields = components(latest)
    tokens = {role: next(iter(parts[p][1])) for role, p in fields.items()}
    total = tokens["current"] + tokens.get("prior_annual", 0) - tokens.get("prior_period", 0)
    dates = [(role, p, parts[p][0], amount(tokens[role])) for role, p in fields.items()]
    return source, pin([dates, amount(total)])


def verify_old(code, name, original, cutoffs, series, q3):
    require(code in RELISTINGS and code == name["ts_code"] and name["delist_date"] == RELISTINGS[code][1],
            "Do not extend an earlier exchange lifetime")
    additional = ("20100930", "20111025", q3) if code == "601268.SH" else None
    counts, keys = Counter(), []
    for day, reason, _ in observations(name, original, cutoffs):
        if (local_date(day) - local_date(name["list_date"])).days < 365:
            continue
        require(reason == "not_yet_available" and day < name["delist_date"], "Wrong original no-publication cohort")
        tag, h = prior_observation(series, day, additional)
        counts[tag] += 1
        keys.append([code, day, tag, h])
    return counts, pin(keys)


def supplement(archive, saved, code, typ):
    req = request(code, typ)
    rows, version = records(archive, req, offline=True)
    require(saved.get(req.key) == version, "Unpinned additional statement")
    return rows


def dated_tokens(rows, period):
    return {(r["f_ann_date"], amount_digest(r["n_income_attr_p"])) for r in rows
            if r["end_date"] == period and r.get("f_ann_date") and r["f_ann_date"] <= "20201231"}


def check_prelisting(gaps, code, period, prior_date, previous, matched, original, earlier):
    """Measure only the missing component. Earlier full-year restatements can still matter."""
    cutoffs = [d for d, needed in gaps[code].items() if period in needed]
    current = str(int(period[:4]) + 1) + period[4:]
    current_docs = dated_tokens(original, current)
    require((matched, amount(previous[0])) in current_docs, "Unmatched current filing")
    out = Counter()
    for d in cutoffs:
        out["observations"] += 1
        newer = any(r["end_date"] > current and r.get("f_ann_date") and r["f_ann_date"] < d
                    for r in original + earlier)
        out["later_current_period"] += int(newer)
        out["known_from_listing"] += int(bool(prior_date and prior_date < d))
        out["known_from_comparison"] += int(matched < d)
    return out


def exception_checks(gaps, archive, saved, original, primary, extra, pages):
    early = {
        "002669.SZ": check_prelisting(gaps, "002669.SZ", "20120331", "20120413", pages["q1"],
                                      "20130423", original["002669.SZ"],
                                      supplement(archive, saved, "002669.SZ", "5")),
        "601558.SH": check_prelisting(gaps, "601558.SH", "20100930", None, pages["q3"],
                                      "20111031", original["601558.SH"],
                                      supplement(archive, saved, "601558.SH", "5")),
    }
    require(sum(r["observations"] for r in early.values()) == 19, "Changed pre-listing set")
    for kind, stamp in (("5", "20120413"), ("4", "20130423")):
        rows = supplement(archive, saved, "002669.SZ", kind)
        require((stamp, amount(pages["q1"][1])) in dated_tokens(rows, "20120331"), "Pre-listing clock mismatch")

    code, period = key = ("000030.SZ", "20101231")
    first, other = primary[key], extra[key]
    require(len(other) == 1 and first["publication"] == "20110427"
            and first["amount_sha256"] == amount(106524406953)
            and other[0]["publication"] == "20110721" and other[0]["amount_sha256"] == amount(pages["change"][0]),
            "Missing sign change")
    earlier, later = (amount(v) for v in pages["change"])
    five = dated_tokens(supplement(archive, saved, code, "5"), period)
    four = dated_tokens(supplement(archive, saved, code, "4"), period)
    require(five == {("20110427", earlier)} and four == {("20120316", later)}
            and ("20120316", later) in dated_tokens(original[code], period), "Different vendor dates")
    ambiguous = Counter()
    for cutoff, needs in gaps[code].items():
        if period not in needs:
            continue
        check = public_check([first, *other], cutoff, ("20110427", {earlier}))
        ambiguous[check] += 1

    code, period = key = ("000587.SZ", "20191231")
    row = primary[key]
    require(row["publication"] == "20200430" and row["state"] == "cancelled"
            and dated_tokens(supplement(archive, saved, code, "5"), period) == {("20200501", row["amount_sha256"])},
            "Different cancellation or source date")
    clock = Counter(public_check([row, *extra[key]], d, ("20200501", {row["amount_sha256"]}))
                    for d, needed in gaps[code].items() if period in needed)
    return {"prelisting": early, "early_sign_change": ambiguous, "one_day_difference": clock}


def report(root=DEFAULT, former=FORMER, additions=ADDITIONS, evidence=EVIDENCE, target=EXTRA):
    pages = documents(former, additions)
    histories, locators = originals(former, pages)
    archive, extra = Archive(root), Archive(target)
    days, names, refs = reference(archive, "development")
    codes = set(RELISTINGS) | {"000030.SZ", "601558.SH", "002669.SZ"}
    listings = {n["ts_code"]: n for n in names if n["ts_code"] in codes}
    versions, pins = verified_manifests(root, "development", ["issuers"], days, names, refs)
    require(pins["issuers"]["versions_sha256"] == ISSUER_SHA, "Changed base capture")
    saved = json.loads((target / "manifests/priority.json").read_bytes())["versions"]
    require(pin(saved) == PINS["priority"], "Different pre-adjustment claims")
    cutoffs = [days[i] for i, tag in calendar_slots(days).items() if tag == "month_end"]
    original = {}
    for req in requests_for("issuers", "development", days, names):
        code = req.params.get("ts_code")
        if req.api == "income" and code in codes:
            rows, version = archive.read(req)
            require(versions[req.key] == version and code not in original, "Changed primary input")
            original[code] = rows
    require(set(original) == codes == listings.keys() and len(cutoffs) == 108, "Wrong listings or dates")
    results = {}
    for code in RELISTINGS:
        counts, trace = verify_old(code, listings[code], original[code], cutoffs, histories[code], pages["prior"][1])
        results[code] = {"months": counts, "inputs_sha256": trace}
    require(sum(d["months"].total() for d in results.values()) == 71, "Different original no-filing population")
    gaps, dated = gap_archive(root)
    require(pin([gaps, dated]) == GAP_SHA, "Changed component gaps")
    primary = filings()
    copies = read_revisions(primary)
    for key in [("000030.SZ", "20101231"), ("000587.SZ", "20191231")]:
        for row in [primary[key], *copies[key]]:
            verify_pdf(row, evidence)
    cases = exception_checks(gaps, extra, saved, original, primary, copies, pages)
    return dict(former=results, evidence=cases, locations_sha256=locators, pages_sha256=pin(PAGES),
                index=FILINGS_SHA, trials_run=0, strategy_input_approved=False, input_changes=0, holdout_locked=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, default=DEFAULT.parent)
    folder = p.parse_args().base
    print(json.dumps(report(*(folder / d.name for d in (DEFAULT, FORMER, ADDITIONS, EVIDENCE, EXTRA))),
                     sort_keys=True, allow_nan=False))
