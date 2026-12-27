"""Compare the fixed exhibit-only extraction with earlier periodic evidence, without changing its selection."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json

from deepstock.data.store import write_json
from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin
from scripts.report_sec_exhibit_history import fixed, original_columns
from scripts.report_sec_exhibit_only import FORMS, KINDS, PROOF, redacted, token
from scripts.report_sec_filing_day import PROOF as WINDOWS, evidence
from scripts.report_sec_publisher_times import HISTORY
from scripts.report_sec_source_pilot import require


def result(cells, eps, role):
    by_kind = {r["kind"]: r["amount"] for r in cells}
    require(len(cells) == 2 and set(by_kind) == set(KINDS), "Different concepts")
    out = {}
    for kind in KINDS:
        term = eps[kind][role]
        if term["state"] != "unique":
            out[kind] = "unresolved"
        elif term["end"] != cells[0]["end"]:
            out[kind] = "date"
        else:
            out[kind] = "same" if by_kind[kind] == token(term["signed"]) else "different"
    return out


def compare(form, view, row, pair, eps):
    current, earlier = pair["current"], pair["candidates"]
    require(view["paired"] and view["prior"] and view["main"], "Unconfirmed duration")
    end, before = view["end"], view["prior"][0]["end"]
    version = view["main"][0]["version"]
    require(all(r["version"] == version and r["form"] == form and r["end"] == end for r in view["main"])
            and all(r["version"] == version and r["form"] == form and r["end"] == before for r in view["prior"]),
            "Mixed fiscal evidence")
    check = dict(form=form, end=end, before=before, strict=view["strict"], lag=view["lag_days"],
                 previous_attachment=bool(row["source"] and row["source"]["version"] == version),
                 current_end=None, earlier_end=None, links=False, single=False, values={}, status="no_report")
    if not current:
        return check
    check["current_end"] = current["period"] == end
    if form != current["form"]:
        check["status"] = "other_duration"
        return check
    if not check["current_end"]:
        check["status"] = "other_end"
        return check
    check["values"]["current"] = result(view["main"], eps, "current")
    if len(earlier) != 1 or earlier[0]["period"] != before:
        check.update(status="no_earlier" if len(earlier) != 1 else "other_prior", earlier_end=False)
        return check
    check.update(earlier_end=True, single=eps["all_single"])
    if check["previous_attachment"]:
        main, prior, state = original_columns(row["cells"], form, end, before)
        check["links"] = state == "located" and all(
            sorted(redacted([dict(x, version=version) for x in original]), key=lambda x: x["kind"]) ==
            sorted(view[key], key=lambda x: x["kind"]) for original, key in ((main, "main"), (prior, "prior")))
        require(check["links"], "Changed locations in originally selected attachment")
    for role in ("prior", "copy"):
        check["values"][role] = result(view["prior"], eps, role)
    statuses = {v for z in check["values"].values() for v in z.values()}
    check["status"] = ("multiple_issuers" if not check["single"] else "different" if "different" in statuses else
                       "matched" if statuses == {"same"} else "unresolved")
    return check


def read(output=OUTPUT):
    before = json.loads((output / "exhibit-only" / (PROOF + ".json")).read_bytes())
    require(pin(before) == PROOF and not before["periodic_inputs"], "Different exhibit-only readings")
    prior = json.loads((output / "exhibit-history" / (HISTORY + ".json")).read_bytes())
    require(pin(prior) == HISTORY, "Changed two-year assessment")
    readings = {r["index"]: r for r in prior["records"]}
    confirmed, originals, packet = fixed(output)
    clock = evidence(output)
    require(readings.keys() == confirmed.keys() and len(readings) == 39 and pin(clock) == WINDOWS,
            "Changed timing or source controls")
    records = []
    for i, (event, row, pair, eps, when) in enumerate(zip(before["events"], originals, frozen(), packet["events"],
                                                         clock["records"], strict=True)):
        require(event["accession"] == row["accession"] and i == event["i"] == row["index"]
                == pair["index"] == eps["index"] == when["i"] and event["cik"] == row["cik"]
                and datetime.fromisoformat(event["acceptance"]) == datetime.fromisoformat(row["accepted"])
                and row["form"] == eps["form"], "Changed event membership")
        checks = {k: compare(k, event["checks"][k], row, pair, eps) for k in FORMS if event["checks"][k]["paired"]}
        primary = readings.get(i)
        same = checks.get(row["form"])
        date_match = bool(same and same["links"])
        if primary:
            require(primary["form"] == row["form"] and primary["issuer"] == event["cik"], "Earlier issuer changed")
        require(when["eps"] == bool(primary and primary["full"] and when["joint"] is not None),
                "Different joint evidence")
        records.append(dict(index=i, cik=event["cik"], readings=checks, source_form=row["form"],
                            earlier_39=bool(primary), earlier_37=bool(primary and primary["full"]),
                            same_cells=date_match, matched=bool(same and same["status"] == "matched"),
                            possible=when["possible"], joint=when["joint"] is not None, four=when["eps"],
                            strict=bool(same and same["strict"])))
    require(len(records) == 200 and sum(r["earlier_37"] for r in records) == 37
            and sum(r["four"] for r in records) == 4, "Different populations")
    return dict(records=records, inputs=[PROOF, WINDOWS, HISTORY], selection_changes=0, trials_run=0,
                strategy_input_approved=False, holdout_locked=True, historical_delivery_verified=False)


def population(rows):
    findings = [v for r in rows for v in r["readings"].values()]
    return dict(events=len(rows), issuers=len({r["cik"] for r in rows}), durations=len(findings),
                located=sum(bool(r["readings"]) for r in rows), both=sum(len(r["readings"]) == 2 for r in rows),
                previous=sum(v["previous_attachment"] for v in findings), states=Counter(v["status"] for v in findings),
                located_issuers=len({r["cik"] for r in rows if r["readings"]}),
                possible_readings=sum(bool(r["readings"]) and r["possible"] for r in rows),
                joint_readings=sum(bool(r["readings"]) and r["joint"] for r in rows),
                values=Counter(v for a in findings for t in a["values"].values() for v in t.values()),
                comparable=Counter(v for a in findings if a["status"] == "matched"
                                   for t in a["values"].values() for v in t.values()),
                matched_ends=Counter(v["form"] for v in findings if v["status"] == "matched"),
                intervals=Counter(v["form"] for v in findings if v["status"] == "other_duration"),
                ends=Counter(str(v["current_end"]) for v in findings), same=sum(r["same_cells"] for r in rows),
                matched=sum(r["matched"] for r in rows), strict=sum(r["matched"] and r["strict"] for r in rows),
                periodic=sum(r["matched"] and r["possible"] for r in rows),
                joint=sum(r["matched"] and r["joint"] for r in rows), four=sum(r["matched"] and r["four"] for r in rows))


def summarize(data):
    records = data["records"]
    return dict(proof=pin(data), all=population(records),
                earlier_39=population([r for r in records if r["earlier_39"]]),
                earlier_37=population([r for r in records if r["earlier_37"]]),
                other=population([r for r in records if r["readings"] and not r["earlier_39"]]),
                verified=population([r for r in records if r["matched"]]),
                source=PROOF, trials_run=0, historical_delivery_verified=False, strategy_input_approved=False,
                holdout_locked=True)


ALIGNMENT = "dcd5f16ada55628bcb1bc9ff317219606158d97c8209c0eb6c95424650681f08"


def report(output=OUTPUT, *, save=False):
    data = read(output)
    result = summarize(data)
    require(result["proof"] == ALIGNMENT, "Changed historical comparison")
    if save:
        path = output / "exhibit-alignment" / (ALIGNMENT + ".json")
        if not path.exists():
            write_json(path, data)
        require(json.loads(path.read_bytes()) == data, "Changed retained comparison")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
