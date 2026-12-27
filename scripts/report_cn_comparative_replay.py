"""Measure single-component comparative sensitivity. Never feed the alternative amount into a signal."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from scripts.audit_cn_statement_timeline import persist, replay
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_monthly_exception_sources import CUTOFF, EVIDENCE as HISTORIES, SCOPE, keyed
from scripts.cn_prior_sample import ALERTS, EXTRA, PRIOR, QUEUE, open_register
from scripts.cn_release_stream import amount, total
from scripts.report_cn_advanced_age import crossing
from scripts.report_cn_advanced_evidence import LOCKS
from scripts.report_cn_comparative_alerts import DEVELOPMENT, EVIDENCE, amounts, review
from scripts.report_cn_dated_repairs import AREA, STREAM, load, pin, require
from scripts.report_cn_prior_sources import active


CONTROL = "2c8bce373e1b176e5c6c62d9fc7d5de8d18649d406fa306a52095baabc47cc70"


def change(current, annual, prior, later):
    require(all(type(v) is int for v in (current, annual, prior, later)) and prior != later,
            "Different exact fen required")
    baseline = current + annual - prior
    alternate = current + annual - later
    require(alternate - baseline == prior - later, "Wrong sign on the changed interim")
    return baseline, alternate, crossing(baseline, alternate)


def evaluate(record, digest, data, values):
    code, prior, then, old, date, changed, cut, role, current, stamp, origin = record["item"]
    issuer, versions, signed, alert = data
    cells = versions["joined"]
    base_total = total(cells, values)
    require(pin(data) == digest and code == issuer and role == "interim" and then <= date < cut <= "20201130"
            and int(prior) + 10000 == int(current) and len(cells) == 3
            and base_total is not None and amount(base_total) == signed["joined"]
            and (total(versions["1"], values) is None) == (origin == "prior_gap"), "Changed dated comparison")
    grouped = {r[0]: r[1:] for r in cells}
    prior_day, prior_amount, prior_kind, _ = active(record["prior"][-1])
    annual_day, annual_amount, _, _ = active(record["intervening"][-1])
    current_day, current_amount, _, _ = active(record["current"][-1])
    later_day, later_amount, kind, _ = active(record["comparison"][-1])
    require((prior_day, prior_amount, current_day, later_day, later_amount, kind) ==
            (then, old, stamp, date, changed, "4") and annual_day < cut and stamp < cut
            and grouped["current"][:3] == [current, stamp, current_amount]
            and grouped["annual"][:3] == [prior[:4] + "1231", annual_day, annual_amount]
            and grouped["interim"][:3] == [prior, then, old] and grouped["interim"][-2:] == [date, changed]
            and "+".join(grouped["interim"][3]) == prior_kind, "Invalid prior component, source or stamp")
    info = record["attributes"]
    status = info["state"]
    unconfirmed = changed in ("!", "-", "?")
    require((alert == "ambiguous") == unconfirmed and (alert == "different") != unconfirmed,
            "Inconsistent comparative control")
    if unconfirmed:
        interpretation = "ambiguous"
        result = "unresolved"
    else:
        a, b = values[old], values[changed]
        original, _, result = change(values[current_amount], values[annual_amount], a, b)
        interpretation = "opposite" if a * b < 0 else "different"
        require(interpretation == status and amount(original) == signed["joined"] and amount(b) == changed,
                "Changed amount or sign control")
    return dict(issuer=code, cutoff=cut, version=digest, pair=pin(record["item"][:6]),
                state=interpretation, result=result, origin=origin,
                order="same" if stamp == date else "before" if date < stamp else "after",
                same_prior_day=date == then, earlier=prior_kind, previous=info["prior_dates"],
                annual=info["annual_dates"], current=info["current_dates"], on_cutoff=info["cutoff_update"],
                also_published=info["current_and_other"], uses_old=info["matching_earlier_version"])


def observe(base):
    stored = open_register(base / EXTRA.name / "review", PRIOR)
    dated = load(base / AREA / "stream", STREAM)
    require(stored["original"] == ALERTS and stored["queue_sha256"] == QUEUE, "Unknown comparison cohort")
    lookup = {(c, d): ref for c, d, _, _, ref in dated["records"] if dated["versions"][ref][3]}
    known = load(base / SCOPE / "sources", HISTORIES)["records"]
    require(len(lookup) == 19068 and len(keyed(known)) == 253720 and pin(known) == CUTOFF
            and lookup == {(r[0], r[1]): r[5] for r in known if r[3] != "none"}, "Different alert denominator")
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("PRAGMA temp_store=MEMORY")
        summary = replay(db, base / DEFAULT.name, base / EXTRA.name, base / EVIDENCE.name, "development", False)
        require(summary["packet_sha256"] == DEVELOPMENT, "Different SQL inputs")
        values, _ = amounts(db, base / DEFAULT.name, base / EXTRA.name)
        _, alerts = review(db, values)
        require(alerts == [r["item"] for r in stored["records"]], "Different dates on accounting rows")
    rows = []
    for record in stored["records"]:
        code, cut = record["item"][0], record["item"][6]
        key = lookup.pop((code, cut))
        rows.append(evaluate(record, key, dated["versions"][key], values))
    require(not lookup and len(rows) == 19068 and len({r["pair"] for r in rows}) == 5281
            and Counter(v["state"] for v in rows) == {"different": 17432, "opposite": 1493, "ambiguous": 143},
            "Wrong population")
    return dict(records=rows, sources=[PRIOR, STREAM, ALERTS, DEVELOPMENT], **LOCKS)


def describe(rows):
    pairs = {}
    for r in rows:
        pairs.setdefault(r["pair"], set()).add(r["result"])
    return dict(months=len(rows), issuers=len({r["issuer"] for r in rows}), dates=len({r["cutoff"] for r in rows}),
                versions=len({r["version"] for r in rows}), pairs=len(pairs),
                varied=sum(len(v) > 1 for v in pairs.values()), trailing=Counter(v["result"] for v in rows),
                component=Counter(v["state"] for v in rows), original=Counter(v["origin"] for v in rows),
                order=Counter(v["order"] for v in rows), same_day=sum(v["same_prior_day"] for v in rows),
                earlier=Counter(v["earlier"] for v in rows), prior_versions=Counter(v["previous"] for v in rows),
                annual=Counter(v["annual"] for v in rows), current=Counter(v["current"] for v in rows),
                on_cutoff=sum(v["on_cutoff"] for v in rows), other_period=sum(v["also_published"] for v in rows),
                previous_match=sum(v["uses_old"] for v in rows))


def report(base, *, save=False):
    packet = observe(base)
    records = packet["records"]
    key = pin(packet)
    require(key == CONTROL, "Changed comparative sensitivity")
    if save:
        require(persist(base / AREA / "comparative-control", packet) == key, "Different alternative diagnostic")
    return dict(proof=key, all=describe(records),
                by_component={k: describe([r for r in records if r["state"] == k])
                              for k in ("opposite", "different", "ambiguous")},
                by_total={k: describe([r for r in records if r["result"] == k])
                          for k in ("opposite", "same_sign", "zero", "unresolved")}, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
