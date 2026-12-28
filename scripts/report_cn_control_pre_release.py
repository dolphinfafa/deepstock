"""Check both pre-release amounts on 002563 and preserve both publication chronologies."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from scripts.report_cn_control_release_bases import (
    CATEGORIES, DATES, DEFAULT, DOCUMENTS, POSITIONS, PRIOR, PROOF as CHRONOLOGY, RATES, REGISTRATION, ROOT as DATED,
    SAFETY, WINDOWS, group, inputs, load, month, observations, original_documents,
    persist, pin, pinned_sessions, rates, relative, require,
)
from scripts.report_cn_monthly_source_register import PROOF as REGISTER, ROOT
from scripts.report_cn_turnover_notices import AREA, cached, norm


PROOF = "a050abecf6996099382b644fceaad994fbf17713ab81658323c603bb3563ac90"
SYMBOL = REGISTRATION + ".SZ"
NOTICES = {"63650795": ("20140310", "20140312"), "1200687041": ("20150311", "20150312")}
AMOUNTS = re.compile(r"\u622a\u81f3\u672c\u516c\u544a\u53d1\u5e03\u4e4b\u65e5,\u516c\u53f8\u603b\u80a1\u672c\u4e3a([0-9,]+)\u4e07\u80a1,\u5c1a\u672a\u89e3\u9664\u9650\u552e\u7684\u80a1\u4efd\u6570\u91cf\u4e3a([0-9,]+)\u4e07\u80a1")
QUANTITY = re.compile(r"(?:\u9996\u6b21\u516c\u5f00\u53d1\u884c\u524d\u5df2\u53d1\u884c\u80a1\u4efd\u9650\u552e\u7684|\u672c\u6b21\u89e3\u9664\u9650\u552e\u7684\u80a1\u4efd)\u6570\u91cf\u4e3a([0-9,]+)\u4e07\u80a1")


def number(token):
    require(re.fullmatch(r"[1-9][0-9]{0,2}(?:,[0-9]{3})*|[1-9][0-9]*", token), "Unexpected digits")
    return int(token.replace(",", ""))*10000


def reading(page, effective):
    balances = AMOUNTS.findall(page)
    release = QUANTITY.findall(page)
    require(len(balances) == len(release) == 1 and effective[4:] == "0312"
            and "\u4e0a\u5e02\u6d41\u901a\u65e5\u671f\u4e3a"+effective[:4]+"\u5e743\u670812\u65e5" in page, "Unconfirmed release terms")
    total, restricted = map(number, balances[0])
    liberated = number(release[0])
    require(0 < liberated == restricted < total, "Inconsistent release and held quantity")
    return dict(issued=total, prior=total-restricted, nominal=total-restricted+liberated)


def published(base):
    documents = original_documents(base)
    proofs = {}
    for n, (day, effective) in NOTICES.items():
        path, = [p for p in documents["documents"] if Path(p).stem == n]
        target = base / AREA
        data, key = cached(target / "pdf" / (n+".pdf"), documents["documents"][path][0], target / "readings")
        pages = [norm(data["pages"][engine][0]) for engine in ("pdfium", "pypdf")]
        require(key == documents["native"][path] and pages[0] == pages[1] and day < effective
                and documents["notices"][n]["text"] == pin(pages[0]) and documents["notices"][n]["published"] == day,
                "Changed original notice")
        result = reading(pages[0], effective)
        require(result["issued"] == result["nominal"] == POSITIONS["issued"]
                and result["prior"] == POSITIONS["registered"], "Does not match April quantities")
        proofs[n] = dict(published=day, effective=effective, version=key, observation=pin(result))
    return proofs


def readings(prior, both, circulating):
    day = prior["day"]
    evidence = {k: rates(*both, n) for k, n in POSITIONS.items()}
    result = {}
    for test in RATES:
        earlier = prior["details"][test]
        hits = {k: relative(day, "20140416") for k, fields in evidence.items() if fields[test] != "out"}
        require(hits == earlier["hits"], "Prior competing tests differ")
        new = {k: relative(day, "20140416" if k == "interim" else "20140310") for k in hits}
        item = dict(hits=hits, references=new, edge=sorted(k for k in hits if evidence[k][test] == "edge"))
        if "clock" in earlier:
            clocks = [earlier["clock"]] if earlier["clock"] != "unresolved" else []
            item.update(old=earlier["clock"], revised=group(clocks+list(new.values())))
        result[test] = item
    return dict(day=day, source=pin(prior), different=prior["different"],
                current=[k for k in sorted(POSITIONS) if POSITIONS[k] == circulating],
                pre_release_after_listing="20140312" <= day < "20140416" and "registered" in result["second"]["hits"],
                checks=result)


def updated(windows, data, revised):
    groupings = []
    for row in windows["records"]:
        sym, day = row["code"], row["day"]
        if sym == SYMBOL:
            groupings.append(revised[day]["checks"]["second"]["revised"])
        else:
            choice, = [v for v in data["records"][sym] if v["day"] == day and v["different"]]
            groupings.append(choice["details"]["second"]["clock"])
    require(len(groupings) == 357 and set(groupings) <= set(CATEGORIES), "Missing source chronology")
    pairs = []
    for old, key in zip(data["months"], windows["months"], strict=True):
        result = month(key, groupings)
        require(result["source"] == old["source"] and result["normal"] == old["normal"],
                "Changed observation window")
        pairs.append(dict(result, previous=old["clocks"]))
    return groupings, pairs


def inspect(base):
    facts = published(base)
    before = load(base / DATED / "chronology", CHRONOLOGY)
    original = load(base / PRIOR / "full-comparison", DATES)["records"][SYMBOL]
    windows = load(base / PRIOR / "disputed-months", WINDOWS)
    register = load(base / ROOT / "register", REGISTER)
    first, extra = observations(base)
    secondary = first | extra
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    records, changes = [], {}
    for source, prior in zip(original, before["records"][SYMBOL], strict=True):
        day = source["day"]
        require(day == prior["day"], "Misaligned session")
        if "different" not in source:
            require(prior == source, "Altered gap")
            records.append(prior)
            continue
        a, b, current = inputs(day, read, secondary, symbol=SYMBOL)
        require(prior["source"] == pin(source) and rates(a, b, current) == source["readings"]["current"],
                "Changed original field")
        record = readings(prior, (a, b), current)
        records.append(record)
        if source["different"]:
            changes[day] = record
    labels, pairs = updated(windows, before, changes)
    require(len(records) == 489 and sum("checks" in v for v in records) == 487 and len(changes) == 52
            and {(v["issuer"], v["cutoff"]) for v in register["records"] if v["later_review"]} ==
            {(v["issuer"], v["cutoff"]) for v in pairs if v["normal"]}, "Changed control population")
    return dict(host="server", inputs=[DOCUMENTS, DATES, CHRONOLOGY, WINDOWS, REGISTER], facts=facts,
                records=records, months=pairs, chronology=labels, **SAFETY)


def counts(data):
    rows = [r for r in data["records"] if "checks" in r]
    use = [r for r in data["months"] if r["normal"]]
    changed = [r for r in rows if r["different"] and r["checks"]["second"]["old"] != r["checks"]["second"]["revised"]]
    return dict(days=len(rows), other=len(data["records"])-len(rows),
                changed=len(changed), pre_release=sum(r["pre_release_after_listing"] for r in rows),
                clocks=Counter(data["chronology"]), windows=len(use),
                months={t: [sum(r["clocks"][t][i] > 0 for r in use) for i in range(3)] for t in CATEGORIES},
                uses={t: [sum(r["clocks"][t][i] for r in use) for i in range(3)] for t in CATEGORIES},
                touched=sum(r["clocks"] != r["previous"] for r in use))


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed earlier comparison")
    if save:
        persist(base / ROOT / "pre-release", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
