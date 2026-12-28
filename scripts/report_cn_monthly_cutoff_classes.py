"""Distinguish dated documentary support from daily rate fits at the 34 disputed monthly cutoffs."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.report_cn_control_pre_release import (
    DATED, DEFAULT, DOCUMENTS, NOTICES, POSITIONS, PRIOR, PROOF as MARCH, REGISTER, ROOT, SAFETY,
    SYMBOL, inputs, load, observations, original_documents, persist, pin, pinned_sessions, published, rates, require,
)
from scripts.report_cn_control_release_bases import PRINTED
from scripts.report_cn_control_transitions import INTERIM, ROOT as BALANCES
from scripts.report_cn_control_fixed_balances import FIXED, TABLES, intervals, units
from scripts.report_cn_control_publication_balance import NOTICE as RELEASE_NOTICE, RELEASE
from scripts.report_cn_monthly_field_uses import (
    ADDITIONS, CALENDAR, CODE, EXERCISE, FINAL, LISTING, NOTICE, ORIGINAL, REFRESH, exercise, market_match,
)
from scripts.report_cn_turnover_controls import EXTERNAL, batches, pairing


PROOF = "ad8165dc98532a96bca57da8747129bda8fdde01d85be95884be285b5b35ceb8"
SOURCES = [REGISTER, MARCH, DOCUMENTS, EXERCISE, CALENDAR, EXTERNAL, PRINTED, INTERIM, FIXED, TABLES, RELEASE_NOTICE, RELEASE]


def anchors(base):
    fiscal = load(base / PRIOR / "issuer-balances", TABLES)["records"]
    fixed = load(base / PRIOR / "fixed-amounts", FIXED)["intervals"]
    notice = load(base / PRIOR / "published-balance", RELEASE_NOTICE)
    autumn = load(base / PRIOR / "listing-amounts", RELEASE)["events"]["september"]
    early = load(base / BALANCES / "interim", INTERIM)["fixed"]["interim_close"]
    printed = load(base / DATED / "printed", PRINTED)["records"]
    first, half = printed["62115627"], printed["62973393"]
    require(early["day"] == "20120803" and first["code"] == half["code"] == "002357"
            and first["day"] == "20130206" < first["effective"] == "20130218"
            and half["period"] == "20130630" and half["day"] == "20130822", "Different earlier controls")
    require(notice["announced"] == "20140307" < notice["trading"] == "20140311"
            and notice["comparison"] == "20140515" and autumn["published"] == "20140910"
            and autumn["effective"] == "20140912" and not autumn["reduced"]
            and sorted(autumn["documents"]) == ["1200219616", "1200219617"], "Changed release dates")
    result = {
        "61364443": ("002357", "closing", early["day"], None, early["markers"]),
        "62115627": ("002357", "conditional", first["day"], first["effective"], first["tests"][1]),
        "62973393": ("002357", "closing", half["day"], None, half["tests"][1]),
        "63645939": ("002564", "nominal", notice["announced"], notice["trading"], notice["records"]["nominal"]["markers"]),
    }
    for n, period, pub in (("62972804", "20130630", "20130822"), ("1200883399", "20141231", "20150422"),
                           ("1201493941", "20150630", "20150826")):
        require((fiscal[n]["day"], fiscal[n]["period"]) == (pub, period), "Changed balance clock")
        result[n] = ("002564", "closing", pub, None, fixed[n+"/closing"])
    bases = autumn["bases"]
    primary = bases["1200141451/actual"]["intervals"]
    require(len(bases) == 4 and all(v["intervals"] == primary and v["date"] ==
            fiscal[k.split("/")[0]]["day"] < autumn["published"] for k, v in bases.items()),
            "Different September bases")
    result["1200219617"] = ("002564", "historical_release", autumn["published"], autumn["effective"], primary)
    for n, (announcement, effective) in NOTICES.items():
        result[n] = (SYMBOL[:6], "gross", announcement, effective, intervals(POSITIONS["issued"], code=SYMBOL[:6]))
    return result


def reference(issuer, day):
    if issuer == "002357.SZ":
        if day == "20130131":
            return ["61364443"]
        if "20130218" <= day <= "20130731":
            return ["62115627"]
        if day == "20131231":
            return ["62973393"]
    if issuer == "002564.SZ":
        if "20140130" <= day <= "20140228":
            return ["62972804"]
        if "20140311" <= day <= "20140430":
            return ["63645939"]
        if "20141231" <= day <= "20150331":
            return ["1200219617"]
        if day == "20151231":
            return ["1200883399", "1201493941"]
    if issuer == SYMBOL and day in ("20140331", "20150331"):
        return ["63650795" if day == "20140331" else "1200687041"]
    require(False, "No predeclared source comparison")


def prior(keys, target, issuer, day, floating):
    tags = []
    for n in keys:
        code, kind, pub, effective, markers = target[n]
        require(code+".SZ" == issuer and pub < day and (not effective or pub < effective <= day),
                "Unknown issue or release timing")
        require(markers == intervals(floating, code=code), "Different earlier amount")
        tags.append(dict(number=n, published=pub, effective=effective, kind=kind))
    require(len({v["kind"] for v in tags}) == 1, "Conflicting comparison kind")
    return tags


def verify(base):
    event = exercise(base / DEFAULT.name, base / ADDITIONS.name)
    require(event["sessions_sha256"] == CALENDAR and event["inputs_sha256"] == EXERCISE
            and event["document_set"] == "dca52a1d0ab83927ef1ef75b3670bc5a3707479372e53475d35a5c3d7b3e8aa3"
            and event["turnover_matches"] == {"reported_float": 15, "old_denominator": 0, "subtract_lock": 0},
            "Exercise evidence changed")
    notices = original_documents(base)["notices"]
    require(notices["63850640"]["published"] == "20140416" and notices["1207851921"]["published"] == "20200523"
            and notices["1208196082"]["published"] == "20200819"
            and notices["1207851921"]["code"] == notices["1208196082"]["code"] == "002862",
            "Unverified registration or distribution")
    return pin(event)


def compare(issue, issuer, day, a, b, floating, issued, price, cap, full):
    require(a[0] == b[0] > 0 and min(floating, issued, price, cap, full) > 0 and b[1] > 0,
            "Missing daily evidence")
    live = rates(a, b, floating)
    matched = [market_match(price*10000, floating, cap), market_match(price*10000, issued, full)]
    result = dict(current=live, market=matched, issued=rates(a, b, issued),
                  same_total=issued == floating, excess=floating > issued, agreement=abs(a[1]*100-b[1]) <= 50)
    if issue == "other_rate":
        require(a[1] > 0 and not result["agreement"] and live["first"] != "out" and floating <= issued,
                "Expected a separate rate question")
    elif issue == "zero_one":
        require((issuer, day) in (("000033.SZ", "20170531"), ("600432.SH", "20180531"))
                and a[1] == 0 and b[1] <= 50 and live["first"] != "out", "Not a displayed zero")
    elif issue == "restriction":
        require(issuer == SYMBOL and "20140416" < day < "20150312" and floating == issued == POSITIONS["issued"]
                and live["first"] == "out" and not market_match(price*10000, POSITIONS["registered"], cap),
                "Wrong share class")
        result.update(countercheck=rates(a, b, POSITIONS["registered"]), filing="63850640", published="20140416")
    elif issue == "distribution":
        require(issuer == "002862.SZ" and "20200523" < "20200529" < day == "20200731" < "20200819"
                and floating == 10*64335450 and issued == 10*120000000 and not any(matched)
                and market_match(price*10000, floating//10, cap) and market_match(price*10000, issued//10, full),
                "Scale or announcement changed")
        result.update(countercheck=rates(a, b, floating//10), filing="1207851921", published="20200523",
                      effective="20200529")
    else:
        require(issue == "exercise" and issuer == CODE and NOTICE < LISTING <= day == "20200930" < REFRESH
                and floating == FINAL > issued == ORIGINAL and live["first"] != "out"
                and result["issued"]["first"] == "out", "Changed exercise basis")
        result.update(filing="1208449730", published=NOTICE, effective=LISTING)
    require(result["agreement"] == (issue != "other_rate") and (all(matched) or issue == "distribution")
            and result.get("countercheck", live)["first"] != "out", "Different price, basis or rate")
    return result


def inspect(base):
    register = load(base / ROOT / "register", REGISTER)
    march = load(base / ROOT / "pre-release", MARCH)
    keys = anchors(base)
    evidence = verify(base)
    require(published(base) == march["facts"], "Unverified March comparison")
    revised = {r["day"]: r["checks"]["second"] for r in march["records"] if r.get("different")}
    pairs, days = pairing(base)
    archive, manifest = batches(base, pairs, days)
    held, extra = observations(base)
    require(manifest["versions"] == EXTERNAL and len(archive) == 734 and not archive.keys() & extra.keys()
            and all(archive[k] == v for k, v in held.items()), "Conflicting external inputs")
    secondary = archive | extra
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    output = []
    for row in register["records"]:
        for link in row["days"]:
            if link["age"]:
                continue
            issuer, day = row["issuer"], row["cutoff"]
            require(row["historical"] == link["historical"] == issuer and day == link["day"]
                    and (("original" in link) != ("secondary" in link)), "Different cutoff evidence")
            a, b, floating = inputs(day, read, secondary, symbol=issuer)
            basic, = [r for r in read(day, "daily_basic") if r["ts_code"] == issuer]
            price = units(secondary[day, issuer][0], 10000)//100
            issued, cap, full = [units(basic[n], 10000) for n in ("total_share", "circ_mv", "total_mv")]
            issue = link.get("original", "other_rate")
            raw = a, b, floating, issued, price, cap, full
            result = compare(issue, issuer, day, *raw)
            if "secondary" in link:
                old = link["secondary"]
                current = old
                readings = prior(reference(issuer, day), keys, issuer, day, floating)
                if issuer == SYMBOL:
                    require(revised[day]["old"] == old, "Changed prior dates")
                    current = revised[day]["revised"]
                result.update(original_clock=old, second_clock=current,
                              basis=readings[0]["kind"], support=readings)
            output.append(dict(issuer=issuer, cutoff=day, source=pin(row), inputs=pin(raw), issue=issue, **result))
    require(len(output) == len({(r["issuer"], r["cutoff"]) for r in output}) == 34, "Missing cutoff evidence")
    return dict(host="server", inputs=SOURCES, exercise=evidence, records=output, **SAFETY)


def counts(data):
    rows = data["records"]
    result = {}
    for k in sorted({r["issue"] for r in rows}):
        seq = [r for r in rows if r["issue"] == k]
        result[k] = dict(count=len(seq), products=sum(all(r["market"]) for r in seq),
                         clocks=Counter(r["second_clock"] for r in seq if "second_clock" in r),
                         before=Counter(r["original_clock"] for r in seq if "original_clock" in r),
                         bases=Counter(r["basis"] for r in seq if "basis" in r))
        for group in ("current", "countercheck", "issued"):
            result[k][group] = {t: sum(r[group][t] != "out" for r in seq if group in r)
                                for t in ("first", "wide", "second")}
    return result


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed cutoff comparisons")
    if save:
        persist(base / ROOT / "at-cutoff", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
