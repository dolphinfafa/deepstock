"""Read both years in the original 8-K result table. Never backdate a periodic comparative."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
import json

from deepstock.data.store import DataStore, write_json
from deepstock.strategies.us.sec_events import sessions
from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin, receipt
from scripts.report_sec_eps_comparisons import statement
from scripts.report_sec_exhibit_eps import FIRST, scan
from scripts.report_sec_exhibit_pairs import delivery, exhibit
from scripts.report_sec_information_timing import lower_bound, spacing
from scripts.report_sec_periodic_eps import CHECKS, KINDS, valid_term
from scripts.report_sec_source_pilot import (
    CLOCKS, GUIDANCE, LAG, LATE, MATCHES, WIRES, check_clock, matched_clocks, require, table,
)

JOINT = "40c3cfd806bac22a74b63d4b9d13a0b449898bd89bdbadd43f7f52a036f0e7f1"
INDICES = "5f8f224d6777178617673b9868d75ca36236f49bd1f7d3631b4c954c641d12a3"


def fixed(output):
    previous = json.loads((output / "exhibit-pairs" / (JOINT + ".json")).read_bytes())
    exhibits = json.loads((output / "exhibit-eps" / (FIRST + ".json")).read_bytes())
    periodic = json.loads((output / "periodic-eps" / (CHECKS + ".json")).read_bytes())
    require(pin(previous) == JOINT and pin(exhibits) == FIRST and pin(periodic) == CHECKS
            and previous["source"] == FIRST and previous["periodic"] == exhibits["terms"] == CHECKS
            and all(x["holdout_locked"] and not x["strategy_input_approved"] for x in (previous, exhibits, periodic)),
            "Changed original exhibit or period registers")
    records = {r["index"]: r for r in previous["cases"] if r["confirmed"]}
    require(pin(list(records)) == INDICES and len(previous["cases"]) == 54 and len(records) == 39
            and len(exhibits["releases"]) == len(periodic["events"]) == 200
            and sum(r["source"] is not None for r in exhibits["releases"]) == 198, "Changed event membership")
    return records, exhibits["releases"], periodic


def original_columns(cells, form, now, before):
    """Require two dated columns on precisely the same two rows. Do not inspect their values."""
    main = [c for c in cells if c["form"] == form and c["end"] == now]
    require(len(main) == 2 and {c["kind"] for c in main} == set(KINDS)
            and main[0]["table"] == main[1]["table"] and main[0]["column"] == main[1]["column"]
            and main[0]["row"] != main[1]["row"], "Changed current exhibit position")
    prior = []
    for x in main:
        candidates = [c for c in cells if c["end"] == before and c["form"] == form and c["kind"] == x["kind"]
                      and c["table"] == x["table"] and c["row"] == x["row"] and c["label_sha"] == x["label_sha"]]
        if len(candidates) != 1:
            return main, [], "missing_date" if not candidates else "multiple"
        prior.append(candidates[0])
    if prior[0]["column"] != prior[1]["column"]:
        return main, [], "different_positions"
    a, b = main[0]["column"]
    c, d = prior[0]["column"]
    if not (0 <= a < b and 0 <= c < d and (a >= d or b <= c)):
        return main, [], "overlap"
    return main, prior, "located"


def within_year(form, eps, role, end):
    if not all(eps[k][role]["state"] == "unique" for k in KINDS):
        return None
    terms = {(eps[k][role]["start"], eps[k][role]["end"]) for k in KINDS}
    if len(terms) != 1:
        return None
    a, b = terms.pop()
    length = (date.fromisoformat(b) - date.fromisoformat(a)).days + 1
    if end != b or not valid_term(form, a, b):
        return None
    if length not in (range(89, 93) if form == "10-Q" else (364, 365, 366, 371)):
        return None
    return a


def period_support(output, store, source, eps, terms, roles):
    from lxml import etree

    raw, ref = receipt(output, store, source)
    parsed = etree.HTML(raw.encode("utf-8"), parser=etree.HTMLParser(no_network=True, encoding="utf-8"))
    out = {}
    for role, end in roles.items():
        start = within_year(source["form"], eps, role, end)
        support = statement(parsed, source, terms[source["url"]], eps, role) if start else {}
        out[role] = dict(start=start, statement=support.get("common", []), digest=ref["body_sha256"])
    return out


def comparison(cells, eps, role):
    values = {c["kind"]: Decimal(c["signed"]) for c in cells}
    require(len(cells) == len(values) == 2 and set(values) == set(KINDS), "Wrong prior columns")
    return {kind: ("unresolved" if eps[kind][role]["state"] != "unique"
                   else "same" if values[kind] == Decimal(eps[kind][role]["signed"]) else "different")
            for kind in KINDS}


def clock(record, pair, public):
    day = date.fromisoformat(pair["session"])
    accepted = datetime.fromisoformat(record["accepted"])
    cutoff = datetime.fromisoformat(record["cutoff"])
    earliest = max(sessions.sec_public_at(accepted, "8-K"), accepted + LAG)
    require(sessions.assign_session(earliest)[0] == day and cutoff == sessions.decision_cutoff(day)
            and earliest < cutoff, "Original decision time changed")
    current, earlier = pair["current"], pair["candidates"][0]

    def bound(r):
        return lower_bound(datetime.fromisoformat(r["accepted"]), date.fromisoformat(r["filed"]))

    now, old = bound(current), bound(earlier)
    require(record["possible"] == (now <= day), "Changed periodic time screen")
    status = "no_record"
    relative = None
    if public is not None:
        require(public["accession"] == record["accession"] and public["recorded_session"] == pair["session"]
                and datetime.fromisoformat(public["acceptance_utc"]) == accepted, "Different release clock")
        checked = check_clock(public)
        status, relative = checked["decision"], checked["relation"]
    count = max(0, len(sessions.sessions_between(day, now)) - 1) if now > day else 0
    return dict(session=pair["session"], current=now.isoformat(), earlier=old.isoformat(),
                possible=now <= day, earlier_possible=old <= day, lag=spacing(now, day), sessions=count,
                public=status, publication=relative)


def inspect(output):
    confirmed, reports, packet = fixed(output)
    pairs, store = frozen(), DataStore(output)
    dated = table(CLOCKS, GUIDANCE | LATE)
    wires = table(WIRES, MATCHES)
    matched_clocks(wires, dated)
    news = wires | dated
    require(len(news) == 47 and len(pairs) == 200, "Changed public reference")
    results = []
    for i, retained in confirmed.items():
        event, row, eps = pairs[i], reports[i], packet["events"][i]
        require(i == event["index"] == row["index"] == eps["index"] and len(event["candidates"]) == 1
                and eps["paired"] and eps["single"], "Wrong year pair")
        source, older = event["current"], event["candidates"][0]
        require(older["cik"] == source["cik"] and int(source["cik"]) == int(row["cik"])
                and retained["cik"] == row["cik"] and source["form"] == older["form"] == row["form"] == eps["form"]
                and older["period"] < source["period"] == row["period"]
                and older["accepted"] < source["accepted"] == row["periodic_accepted"]
                and source["filed"] == row["filed"] and row["source"]["version"] == retained["exhibit"],
                "Different issuer or fiscal period")
        raw = delivery(row)
        observed = scan(raw)
        require(observed["cells"] == row["cells"], "Different original positions")
        new, old, state = original_columns(row["cells"], row["form"], row["period"], older["period"])
        require(pin(new) == retained["positions"] and exhibit(raw, new, empty_controls=True) == "verified",
                "Current table no longer verified")
        previous = exhibit(raw, old, empty_controls=True) if old else state
        proof = period_support(output, store, source, eps, packet["terms"],
                               {"current": row["period"], "copy": older["period"]})
        proof.update(period_support(output, store, older, eps, packet["terms"], {"prior": older["period"]}))
        current = proof["current"]
        require(current["digest"] == retained["periodic"] and current["statement"]
                and all(x == "same" for x in comparison(new, eps, "current").values()), "Current period disagrees")
        same_table = bool(set(proof["copy"]["statement"]) & set(current["statement"]))
        same_period = bool(proof["prior"]["start"] and proof["prior"]["start"] == proof["copy"]["start"])
        eligible = bool(eps["all_single"] and same_table and same_period and proof["prior"]["statement"])
        compare = {key: comparison(old, eps, key) for key in ("prior", "copy")} if previous == "verified" else {}
        results.append(dict(index=i, issuer=row["cik"], form=row["form"], opening=retained["both"],
                            clock=clock(row, event, news.get(i)), located=state, check=previous,
                            earlier_positions=pin(old) if old else None, versions=proof, single=eps["all_single"],
                            same_table=same_table, same_period=same_period, compared=compare,
                            full=eligible and previous == "verified"))
    return results


def totals(rows):
    joint = [r for r in rows if r["full"]]
    exact = {k: Counter(x["compared"][k][kind] for x in joint for kind in KINDS) for k in ("prior", "copy")}
    effect = Counter()
    for r in joint:
        earlier, later = (all(s == "same" for s in r["compared"][role].values()) for role in ("prior", "copy"))
        effect["both" if earlier and later else "earlier" if earlier else "later" if later else "neither"] += 1
    return dict(events=len(rows), issuers=len({r["issuer"] for r in rows}),
                public=Counter(x["clock"]["public"] for x in rows),
                publisher=Counter(x["clock"]["publication"] or "absent" for x in rows),
                lag=Counter(x["clock"]["lag"] for x in rows), earlier_in_time=sum(x["clock"]["earlier_possible"] for x in rows),
                positioned=Counter(r["located"] for r in rows), checked=Counter(r["check"] for r in rows),
                single=sum(r["single"] for r in rows), periods=sum(r["same_period"] for r in rows),
                displayed=sum(bool(r["versions"]["prior"]["statement"]) for r in rows),
                same_table=sum(r["same_table"] for r in rows), linked=len(joint),
                linked_issuers=len({r["issuer"] for r in joint}), by_value=exact, matches=effect,
                linked_possible=sum(x["clock"]["possible"] for x in joint),
                linked_strict=sum(x["opening"] for x in joint),
                linked_public=Counter(x["clock"]["public"] for x in joint),
                linked_lag=Counter(x["clock"]["lag"] for x in joint))


def report(output=OUTPUT, *, save=False):
    records = inspect(output)
    data = dict(records=records, retained=JOINT, holdout_locked=True, strategy_input_approved=False,
                historical_delivery_verified=False, timing_adjustments=0, trials_run=0)
    key = pin(data)
    if save:
        path = output / "exhibit-history" / (key + ".json")
        if not path.exists():
            write_json(path, data)
        require(pin(json.loads(path.read_bytes())) == key, "Changed exhibit history")
    return dict(evidence=key, all=totals(records), annual=totals([r for r in records if r["form"] == "10-K"]),
                quarter=totals([r for r in records if r["form"] == "10-Q"]),
                possible=totals([r for r in records if r["clock"]["possible"]]),
                holdout_locked=True, historical_delivery_verified=False, strategy_input_approved=False,
                timing_adjustments=0, trials_run=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(save=args.save), sort_keys=True))
