"""Review additional annual and quarterly pairs of represented issuers. Read-only local archive."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json

from scripts.capture_sec_periodic_linked_originals import (
    GUARDS, PROOFS, QUEUE, ROOT, DataStore, pin, previous, receipt, require, source_list, write_json,
)
from scripts.report_sec_periodic_other_coverage import assess, explain, facts, measure, projection, review
from scripts.report_sec_periodic_quarterly_boundaries import check_one, compare, destinations, navigation
from scripts.report_sec_periodic_quarterly_pairs import (
    ARCHIVE_CHECKS, PROOF as EARLIER, ROOT as ARCHIVE, SOURCE, clocks, comparison, digest, history, inventory,
)


PROOF = "a5a2d45e26ea2214a4eb27ada01b6a20d826bd385f234483b76939053771674f"
SOURCES = [QUEUE, PROOFS[5], EARLIER]


def annual(issuers, entries):
    path = SOURCE / "calibration.json"
    require(digest(path) == ARCHIVE_CHECKS[path.name], "Changed acceptance clock")
    mode = json.loads(path.read_bytes())["mode"]
    by_date = {(r["cik"], r["period"]): k for k, r in entries.items() if r["form"] == "10-K"}
    require(len(by_date) == sum(r["form"] == "10-K" for r in entries.values()), "Nonunique original year")
    seen, records = set(), []
    for cik in sorted(issuers):
        file = json.loads((SOURCE / "submissions" / f"{cik}.json").read_bytes())
        require(int(file["cik"]) == cik, "Wrong annual issuer")
        for row in file["rows"]:
            if row["form"] != "10-K/A" or not "2022-01-01" <= row["filing_date"] <= "2024-12-31":
                continue
            acc = row["accession"]
            stamp = history.bulk_acceptance_to_utc(row["acceptance_bulk"], mode)
            require(int(row["cik"]) == cik and history.ACCESSION.fullmatch(acc) and (cik, acc) not in seen,
                    "Repeated annual amendment")
            seen.add((cik, acc))
            key = by_date.get((cik, row["report_date"]))
            if key:
                require(stamp > datetime.fromisoformat(entries[key]["accepted"]) and entries[key]["accession"] != acc,
                        "Inverted amendment acceptance")
            records.append(dict(cik=cik, original=key, source=pin(row), accepted=stamp.isoformat()))
    return records


def original_dates(row, reading, section, nav):
    require(row["form"] in ("10-Q", "10-K") and nav["risk"] == reading["original"]
            and section["risk"]["status"] == reading["status"] and pin(section["risk"]) == reading["fragment"]
            and (row["form"] == "10-Q" or reading["revised"] == reading["original"]),
            "Unverified risk boundary or use of quarterly adjustment on annual filing")
    if reading["original"]["status"] == "both":
        require(reading["revised"] == reading["original"], "A prior link moved")


def without_bounds(section, original, proposal):
    """A shifted link cannot recover an absent printed heading or ending."""
    require(section["words"] is None and proposal["status"] == original["status"] == "unbounded",
            "Recovered an unbounded section")
    return dict(fragment=pin(section), original=original, revised=original, gain=False, status=section["status"],
                ignored=proposal if proposal != original else None)


def quarterly(args, text, section, nav, *, split):
    fragment = section["risk"]
    if fragment["words"] is not None or not nav["same_projection"]:
        return compare(*args, text, section, nav, split=split)
    stream, positions, links = args
    current = check_one(stream, positions, links, "10-Q", "risk", fragment, {})
    require(stream == "".join(text.split()) and nav["risk"] == current,
            "Unverified text projection for unbounded section")
    revised, _ = destinations(*args, split=split)
    candidate = check_one(stream, revised, links, "10-Q", "risk", fragment, {})
    return without_bounds(fragment, current, candidate)


def document(store, row, ref):
    raw, checked = receipt(ROOT, store, row)
    require(ref == checked and ref["url"] == row["url"], "Primary receipt mismatch")
    native = projection(raw, ref)
    text = native["text"]
    section = measure(row, native)
    nav = assess(raw, text, section)
    first = facts(raw, row)
    extended = facts(raw, row, include_dei_2021=True)
    changed = pin(first) != pin(extended)
    require(not changed or first["skipped"].get("unsupported_namespace"), "Unexpected fiscal revision")
    if row["form"] == "10-Q":
        args = navigation(raw)
        simple = quarterly(args, text, section, nav, split=False)
        reading = quarterly(args, text, section, nav, split=True)
        require(not simple["gain"] or reading["revised"] == simple["revised"], "Conflicting quarterly headings")
        reading["single"] = simple
    else:
        reading = dict(fragment=pin(section["risk"]), original=nav["risk"], revised=nav["risk"],
                       status=section["risk"]["status"], gain=False)
    original_dates(row, reading, section, nav)
    block = dict(input=pin(row), receipt=pin(ref), terms=pin([section, nav, first]), extended=pin(extended),
                 fiscal=first["status"], later=extended["status"], changed=changed,
                 period=row["period"], accepted=row["accepted"], identity=section["identity"],
                 reading=reading, **explain(native, section, nav))
    return (block, section, nav, first), (block, section, nav, extended)


def check_pair(pair, a, b, prior):
    require(pair["keys"] == [pin(a), pin(b)] and a["form"] == b["form"] == pair["form"]
            and a["cik"] == b["cik"] == pair["cik"] and pair["mapping"] == "unique" and pair["result"] == "collect"
            and a["filed"].startswith("2024-") and not (a["url"] == b["url"] or a["accession"] == b["accession"]),
            "Unexpected pair, identity or order")
    if pair["form"] == "10-Q":
        require(prior and prior["group"] == "missing" and prior["keys"] == pair["keys"]
                and prior["first"] == pair["first"] and prior["cik"] == pair["cik"]
                and not prior["observed"] and prior["comparison"] is None, "New pair not previously missing")


def paired(store, pair, docs, inputs, earlier, notes):
    keys = pair["keys"]
    a, b = (docs[k] for k in keys)
    prior = earlier.get(keys[0])
    check_pair(pair, a, b, prior)
    old, revised = [], []
    for k in keys:
        original = inputs[k]
        require(original["key"] == k and original["pair"] == pin(pair) and original["form"] == pair["form"],
                "Changed document position")
        left, right = document(store, docs[k], original["ref"])
        old.append(left)
        revised.append(right)
    baseline = review(a, b, *old)
    samples = [r[0] for r in revised]
    reading = comparison(a, b, revised, [r["reading"] for r in samples], None)
    require(baseline["details"]["flags"] == reading["before"]["details"]["flags"] and
            (any(r["changed"] for r in samples) or baseline == reading["before"]),
            "Extended fiscal tags changed the section test")
    amendments = clocks(keys, notes[pair["form"]], a["accepted"])
    if pair["form"] == "10-Q":
        require(prior["amendments"] == amendments, "Unreconciled quarterly amendments")
    return dict(keys=keys, form=pair["form"], cik=pair["cik"], first=pair["first"], selected=pin(pair),
                baseline=baseline, comparison=reading, documents=samples, amendments=amendments)


def examine(*, progress=False, limit=None):
    queue = source_list()
    raw = previous(ROOT / "verified", PROOFS[5])
    data, entries, quarters = inventory()
    original = previous(ARCHIVE / "quarterly-pairs", EARLIER)
    notes = {"10-Q": quarters, "10-K": annual(data["issuers"], entries)}
    earlier = {r["keys"][0]: r for r in original["records"]}
    inputs = {r["key"]: r for r in raw["records"]}
    require(pin(queue) == raw["queue"] == QUEUE and raw["stage"] == 5 and list(inputs) == queue["order"]
            and len(inputs) == len(raw["records"]) == 744 and all(entries[k] == v for k, v in queue["docs"].items())
            and len(earlier) == 514 and original["amendments"] == quarters, "Mismatch to earlier originals")
    store = DataStore(ROOT)
    result = []
    for i, pair in enumerate(queue["pairs"][:limit], 1):
        if progress and (i <= 3 or i % 25 == 0):
            print("Pair", i, flush=True)
        result.append(paired(store, pair, queue["docs"], inputs, earlier, notes))
    if limit is None:
        require(Counter(r["form"] for r in result) == {"10-Q": 323, "10-K": 49}
                and len({r["cik"] for r in result}) == 152, "Changed filing counts")
    return dict(host="quantitative", inputs=SOURCES, records=result, amendments=notes,
                outcomes_examined=False, **GUARDS)


def counts(data):
    def profile(rows):
        docs = [r for e in rows for r in e["documents"]]
        return dict(pairs=len(rows), issuers=len({r["cik"] for r in rows}),
                    old=Counter(r["baseline"]["details"]["status"] for r in rows),
                    extended=Counter(r["comparison"]["before"]["details"]["status"] for r in rows),
                    changed=sum(d["changed"] for d in docs),
                    common=sum(r["comparison"]["before"]["same"] for r in rows),
                    mdna=sum(r["comparison"]["before"]["mdna"] for r in rows),
                    ignored=sum(bool(d["reading"].get("ignored")) for d in docs),
                    recovered=sum(d["reading"]["gain"] for d in docs),
                    old_risk=sum(r["comparison"]["old"]["risk"] for r in rows),
                    risk=sum(r["comparison"]["new"]["risk"] for r in rows),
                    old_both=sum(r["comparison"]["old"]["both"] for r in rows),
                    both=sum(r["comparison"]["new"]["both"] for r in rows),
                    joint_issuers=len({r["cik"] for r in rows if r["comparison"]["new"]["both"]}),
                    notes=sum(len(r["amendments"]) for r in rows),
                    prior_notes=sum(n["before_current"] for r in rows for n in r["amendments"]))
    return {form: profile([r for r in data["records"] if r["form"] == form]) for form in ("10-Q", "10-K")}


def report(*, save=False):
    doc = examine()
    require(pin(doc) == PROOF, "Changed annual or quarterly evidence")
    if save:
        path = ROOT / "linked-pairs" / (PROOF+".json")
        if not path.exists():
            write_json(path, doc)
        require(previous(path.parent, PROOF) == doc, "Unverified retained coverage")
    return dict(proof=PROOF, counts=counts(doc), outcomes_examined=False, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
