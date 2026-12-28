"""Reconcile the disclosure and use dates of each prior 357-date comparison. Offline only."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.report_cn_control_pre_release import PROOF as MARCH, REGISTER, ROOT
from scripts.report_cn_control_release_bases import (
    CATEGORIES, DEFAULT, FEBRUARY, FIXED, NEXT, PRINTED, PRIOR, PROOF as HISTORY, ROOT as DATED, SAFETY, WINDOWS,
    bases, group, load, persist, pin, relative, require,
)
from scripts.report_cn_control_transitions import (
    CHANGES, CODE, EARLY, INTERIM, PROOF as ADDITIONS, ROOT as FINAL, tests as sources,
)
from scripts.report_cn_control_fixed_balances import TABLES
from scripts.report_cn_control_publication_balance import PROOF as PUBLIC
from scripts.report_cn_control_availability import PROOF as LISTING
from scripts.report_cn_turnover_controls import pairing


PROOF = "2abc8bdd039a76d761ac3b68dea22f5301eed6f813fb915e3f22a2c657809748"
INPUTS = [REGISTER, MARCH, FEBRUARY, FIXED, NEXT, PRINTED, HISTORY, WINDOWS, CHANGES, INTERIM, ADDITIONS,
          TABLES, PUBLIC, LISTING]
PERIODS = ("prior", "between", "on_cutoff", "subsequent", "unresolved")


def collect(base):
    evidence = load(base / DATED / "printed", PRINTED)["records"]
    earlier = load(base / DATED / "printed-checks", NEXT)["records"]
    transfer = load(base / DATED / "february", FEBRUARY)
    fiscal = load(base / PRIOR / "issuer-balances", TABLES)["records"]
    comparisons = load(base / PRIOR / "fixed-checks", FIXED)["records"]
    listed = load(base / PRIOR / "listing-checks", LISTING)["observations"]
    public = load(base / PRIOR / "publication-checks", PUBLIC)["records"]
    interim = load(base / FINAL / "interim", INTERIM)
    changes = load(base / FINAL / "changes", CHANGES)
    final = load(base / FINAL / "matches", ADDITIONS)["records"]
    chronology = load(base / DATED / "chronology", HISTORY)["records"]
    revision = load(base / ROOT / "pre-release", MARCH)
    revised = {r["day"]: r["checks"]["second"] for r in revision["records"] if r.get("different")}
    target = {}
    for issuer, records in chronology.items():
        code = issuer[:6]
        dates = bases(code, transfer, evidence)[1]
        additions = sources(code, interim, changes["records"]) if code in (EARLY, CODE) else {}
        for i, row in enumerate(records):
            if not row.get("different"):
                continue
            day = row["day"]
            old, new = earlier[issuer][i], final[issuer][i]
            require(old["day"] == new["day"] == day and old["different"] and new["different"]
                    and old["source"] == row["source"] and pin(row) == new["source"], "Misaligned day")
            hits = {}
            for k, timing in old["matches"]["second"].items():
                pub = evidence[k.split("/")[0]]["day"]
                require(relative(day, pub) == timing[0], "Different printed date")
                hits["printed/"+k] = pub
            detail = row["details"]["second"]
            for k, value in detail["hits"].items():
                require(relative(day, dates[k]) == value, "Changed applied amount date")
                hits["combined/"+k] = dates[k]
            for k, value in new["details"]["second"]["matches"].items():
                pub = additions[k]["day"]
                require(relative(day, pub) == value, "Different late document")
                hits["added/"+k] = pub
            if issuer == "002564.SZ":
                original, schedule, announced = comparisons[i], listed[i], public[i]
                require(original["day"] == day == schedule["day"] == announced["day"]
                        and not any(r["rates"]["second"] != "out" for r in schedule["checks"].values())
                        and not announced["flags"]["second"]["notice"], "New listing amount or notice fit")
                for k, record in original["observations"].items():
                    if record["rates"]["second"] != "out":
                        pub = fiscal[k.split("/")[0]]["day"]
                        require(record["timing"] == "published_"+("before" if pub < day else "later") and pub != day,
                                "Changed fiscal clock")
                        hits["fixed/"+k] = pub
            previous = group([relative(day, t) for t in hits.values()])
            require(previous == detail["clock"] == new["details"]["second"]["clock"], "Earlier comparisons differ")
            if issuer == "002563.SZ":
                record = revised[day]
                require(record["old"] == previous and record["hits"] == detail["hits"], "Revised source mismatch")
                if "registered" in record["hits"]:
                    hits["prior_release/63650795"] = revision["facts"]["63650795"]["published"]
            earliest = min(hits.values(), default=None)
            label = relative(day, earliest) if earliest else "unresolved"
            require((issuer, day) not in target and label in CATEGORIES and
                    (issuer != "002563.SZ" or revised[day]["revised"] == label), "Unverified issuer-day link")
            target[issuer, day] = dict(day=day, issuer=issuer, previous=previous, original=row["source"],
                                      evidence=hits, earliest=earliest, clock=label)
    return target, revision


def stage(day, cutoff, pub):
    require(day <= cutoff, "Future observation")
    if not pub:
        return "unresolved"
    if pub < day:
        return "prior"
    if pub < cutoff:
        return "between"
    return "on_cutoff" if pub == cutoff else "subsequent"


def window(row, dates, positions, existing, single):
    cutoff = row["cutoff"]
    clocks = {k: [0, 0, 0] for k in CATEGORIES}
    seen, use = set(), []
    for index, age in row["window"]:
        require(0 <= index < len(dates) and index not in seen, "Invalid or repeated evidence")
        seen.add(index)
        item = dates[index]
        day = item["day"]
        require(item["issuer"] == row["issuer"] and 0 <= age < 250 and positions[cutoff]-positions[day] == age,
                "Wrong historical session")
        label = stage(day, cutoff, item["earliest"])
        require(item["clock"] != "same_day" and (item["clock"] == "earlier") == (label == "prior")
                and (item["clock"] == "unresolved") == (label == "unresolved") and (age or label != "between"),
                "Unverified clock conversion")
        for j, n in enumerate((250, 20, 1)):
            clocks[item["clock"]][j] += age < n
        use.append([index, age, label])
    require(use and pin(row) == existing["source"] and existing["clocks"] == clocks,
            "Different prior chronology or empty window")
    return dict(cutoff=cutoff, issuer=row["issuer"], normal=row["normal"], single=single, dated=use, source=pin(row))


def inspect(base):
    targets, revised = collect(base)
    register = load(base / ROOT / "register", REGISTER)
    windows = load(base / PRIOR / "disputed-months", WINDOWS)
    _, calendar = pairing(base)
    positions = {d: i for i, d in enumerate(calendar)}
    dates = []
    for row, previous in zip(windows["records"], revised["chronology"], strict=True):
        hit = targets.pop((row["code"], row["day"]))
        require(row["evidence"] == hit["original"] and hit["clock"] == previous, "Changed earlier day comparison")
        dates.append(hit)
    keys = {(r["issuer"], r["cutoff"]): r for r in register["records"] if r["later_review"]}
    rows = []
    for old, current in zip(windows["months"], revised["months"], strict=True):
        key = old["issuer"], old["cutoff"]
        review = keys.pop(key, None)
        require(old["normal"] == bool(review), "Changed reviewed population")
        x = window(old, dates, positions, current, bool(review and len(review["days"]) == 1))
        if review:
            prior = {a["day"]: a["secondary"] for a in review["days"] if "secondary" in a}
            require(prior == {dates[i]["day"]: dates[i]["previous"] for i, _, _ in x["dated"]},
                    "Different control links")
        rows.append(x)
    require(not keys and not targets and len(dates) == 357 and len(rows) == 85 and sum(x["normal"] for x in rows) == 79
            and sum(x["single"] for x in rows) == 12, "Wrong historical comparison count")
    return dict(host="server", inputs=INPUTS, records=dates, months=rows, **SAFETY)


def tally(rows, width):
    require(width in (1, 20, 250), "Unknown use interval")
    counts, windows = Counter(), Counter()
    union, delayed, alone = 0, 0, 0
    for row in rows:
        labels = [v for _, age, v in row["dated"] if age < width]
        require(set(labels) <= set(PERIODS), "Unexpected publication stage")
        if labels:
            counts.update(labels)
            windows.update(set(labels))
            union += 1
            delayed += bool(set(labels) - {"prior", "between"})
            alone += set(labels) == {"between"}
    return dict(distinct=union, uses=sum(counts.values()), missing_by_close=delayed, only_between=alone,
                labels=counts, windows=windows)


def counts(data):
    dates, rows = data["records"], data["months"]
    sources = Counter((r["issuer"], r["earliest"]) for r in dates)
    return dict(earliest=[[k, t, n] for (k, t), n in sources.items()],
                groups={tag: {width: tally([r for r in rows if tag == "all" or r[tag]], width)
                              for width in (250, 20, 1)} for tag in ("all", "normal", "single")})


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Date comparison changed")
    if save:
        persist(base / ROOT / "by-cutoff", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
