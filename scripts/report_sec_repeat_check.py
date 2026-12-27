"""Check the frozen repeat-only diagnostic against independent SEC evidence. Never pool it with the original set."""
from __future__ import annotations

import argparse
import json

from deepstock.data.store import DataStore, write_json
from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin
from scripts.report_sec_exhibit_alignment import ALIGNMENT, compare
from scripts.report_sec_exhibit_history import CHECKS, FIRST, JOINT, clock, fixed, period_support
from scripts.report_sec_primary_windows import PRIMARY, locked
from scripts.report_sec_repeated_exhibits import PROOF, REPEATS, require

COMPARISON = "df7d0f9d4bf7f152da1dd06799e20ba3621e3180c4d94ad20f7d1921b6f757dd"


def by_table(form, check, initial, primary, original, pair, eps):
    """Reopen every matching location. Each table must independently reproduce the same comparison."""
    version = original["source"]["version"]
    header = primary["links"][version]
    require(check["status"] == "multiple" and check["accepted"] and not initial["paired"]
            and initial["current"] == "repeated" and initial["end"] == check["latest"]
            and len(check["checks"]) > 1, "Not a repeat-only comparison")
    results, seen = [], set()
    for item in check["checks"]:
        cells = item["main"] + item["prior"]
        tables = {c["table"] for c in cells}
        require(len(tables) == 1 and len(cells) == 4 and all(c["version"] == version for c in cells)
                and not seen.intersection(tables), "Wrong repeated table or original version")
        seen.update(tables)
        subset = dict(original, cells=[c for c in original["cells"] if c["table"] in tables])
        view = dict(main=item["main"], prior=item["prior"], paired=True, end=check["latest"],
                    lag_days=initial["lag_days"], strict=check["strict"])
        assessment = compare(form, view, subset, pair, eps)
        require(assessment["previous_attachment"] and assessment["links"], "Unverified original cells")
        results.append(assessment)
    require(len({pin(x) for x in results}) == 1, "Different table comparisons")
    return dict(tables=sorted(seen), direct=header["direct"], visible=header["visible"], result=results[0])


def measure(output):
    repeats = locked(output / "exhibit-repeats", REPEATS)
    original = locked(output / "exhibit-only", PROOF)
    primary = locked(output / "primary-issuers", PRIMARY)
    matches = locked(output / "exhibit-alignment", ALIGNMENT)
    require(not primary["exhibit_inputs"] and not primary["periodic_inputs"] and not repeats["periodic_inputs"]
            and not original["periodic_inputs"] and repeats["original"] == PROOF, "Changed independent evidence")
    confirmed, reports, packet = fixed(output)
    cases, store = [], DataStore(output)
    events = zip(repeats["events"], original["events"], primary["records"], matches["records"], reports,
                 frozen(), packet["events"], strict=True)
    for i, (event, source, root, alignment, row, pair, eps) in enumerate(events):
        require(i == event["i"] == source["i"] == root["i"] == alignment["index"] == row["index"] == pair["index"]
                == eps["index"] and source["accession"] == root["accession"] == row["accession"]
                and source["cik"] == root["cik"] == alignment["cik"] == row["cik"]
                and source["primary"] == root["primary"] and source["documents"].keys() == root["links"].keys(),
                "Changed membership, issuer or source receipts")
        for form, check in event["forms"].items():
            if check["status"] != "multiple":
                continue
            require(i not in confirmed and not alignment["readings"] and not alignment["earlier_39"]
                    and not alignment["earlier_37"] and not alignment["four"], "Not an isolated repeated reading")
            require(len(pair["candidates"]) == 1 and eps["paired"], "No comparable fiscal history")
            current, prior = pair["current"], pair["candidates"][0]
            require(int(row["cik"]) == int(current["cik"]) == int(prior["cik"])
                    and form == current["form"] == prior["form"] == row["form"] == eps["form"]
                    and current["period"] == row["period"] == check["latest"] and prior["period"] == check["earlier"]
                    and prior["accepted"] < current["accepted"] == row["periodic_accepted"]
                    and row["filed"] == current["filed"], "Different periodic pair")
            tables = by_table(form, check, source["checks"][form], root, row, pair, eps)
            proof = period_support(output, store, current, eps, packet["terms"],
                                   {"current": current["period"], "copy": prior["period"]})
            proof.update(period_support(output, store, prior, eps, packet["terms"], {"prior": prior["period"]}))
            shared = bool(set(proof["current"]["statement"]) & set(proof["copy"]["statement"]))
            year = bool(proof["prior"]["start"] and proof["prior"]["start"] == proof["copy"]["start"])
            when = clock(row, pair, None)
            require(when["possible"] == alignment["possible"], "Different time screen")
            cases.append(dict(i=i, single=root["single"], item=root["item"] == [True, True], checks=tables,
                              statements=proof, shared=shared, same_period=year, displayed=bool(proof["prior"]["statement"]),
                              timing={k: when[k] for k in ("possible", "earlier_possible", "lag", "sessions")},
                              periodic_clock=alignment["joint"]))
    require(len(repeats["events"]) == 200 and len(cases) == 1, "Different repeat-only population")
    return dict(records=cases, inputs=[REPEATS, PROOF, PRIMARY, ALIGNMENT, FIRST, JOINT, CHECKS],
                trials_run=0, selection_changes=0, holdout_locked=True, strategy_input_approved=False,
                historical_delivery_verified=False)


def report(output=OUTPUT, *, save=False):
    packet = measure(output)
    key = pin(packet)
    require(key == COMPARISON, "Different repeat-only issuer and clock checks")
    if save:
        path = output / "exhibit-repeat-check" / (key + ".json")
        if not path.exists():
            write_json(path, packet)
        require(json.loads(path.read_bytes()) == packet, "Different repeat-only comparison")
    row, = packet["records"]
    result = row["checks"]["result"]
    return dict(proof=key, tables=len(row["checks"]["tables"]), direct=row["checks"]["direct"],
                visible=row["checks"]["visible"], status=result["status"], strict=result["strict"],
                values=result["values"], **{k: v for k, v in row.items() if k not in {"i", "checks", "statements"}},
                **{k: v for k, v in packet.items() if k not in {"records", "inputs"}})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
