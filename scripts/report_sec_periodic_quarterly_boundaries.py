"""Compare printed quarterly risk boundaries to verified local links, preserving original text."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from scripts.report_sec_navigation import (
    TARGET, check_one, heading_start, navigation, position_map, qualify,
)
from scripts.report_sec_periodic_other_coverage import (
    GUARDS, PARTIAL, PROOF as COVERAGE, PROOFS, QUEUE, ROOT, DataStore, all_receipts, assess, facts,
    find, inventories, measure, pin, previous, projection, receipt, require, source_list, write_json,
)
from scripts.report_sec_periodic_sections import headings, valid_end


PROOF = "79cdc166ceb2d8da1f3dba9eb8499c12ff8f9d13b16c35b9a084f4ec8972fcef"
SINGLE = ("7c21fb3094c0c5df8e6d7e918b05302c5634d2f8c7bad8ae03c42a0a4df1375c",
          "2b4cc56300b5110bf9e683c98be803f9b2320b9e7c2c3a36026d858b6f72aada")
REVISED = ("6dae637df2aded84fb84f1d22ff16b3baac357656de8af2b076c7f22f0167a70",
           "a9e5556d04dab50902e25321bfce5ad3b1bf5949402c20f10145dff76a5b2c24")
DESTINATION = ROOT / "quarterly-boundaries"
LABEL = "TableofContents"
FORM = "10-Q"
PART, ITEM, ENDS = TARGET[FORM, "risk"]


def running_headers(links, *, split):
    for i, (a, b, name, title) in enumerate(links):
        if title == LABEL:
            yield a, b, name, title
        elif split and title in ("Table", "Tableof") and i+1 < len(links):
            c, d, target, tail = links[i+1]
            if b == c and name == target and title+tail == LABEL:
                yield a, d, name, LABEL


def destinations(stream, positions, links, *, split=True):
    """Skip one exact, backward-linked running header only when it directly precedes a typed item."""
    # Confirm a table of typed forward risk and subsequent item links before the body.
    starts = [(a, b, positions[ref][0]) for a, b, ref, title in links
              if len(positions.get(ref, [])) == 1 and b <= positions[ref][0]
              and qualify(title, PART, ITEM, "riskfactors")]
    tables = [(a, stop, first) for a, b, first in starts for begin, stop, ref, title in links
              if b <= begin < stop <= first and len(positions.get(ref, [])) == 1
              and positions[ref][0] > first and any(qualify(title, PART, n, c) for n, c in ENDS)]
    back = {}
    for a, b, name, text in running_headers(links, split=split):
        points = positions.get(name, [])
        if (text == LABEL and stream[a:b] == LABEL and len(points) == 1 and 0 <= points[0] < a
                and any(points[0] <= start < stop <= risk <= a for start, stop, risk in tables)):
            back.setdefault(a, []).append((b, points[0]))
    revised = dict(positions)
    moved = []
    for name, points in positions.items():
        if len(points) != 1:
            continue
        p = points[0]
        if len(back.get(p, [])) != 1:
            continue
        stop, target = back[p][0]
        typed = [(n, c) for n, c in ((ITEM, "riskfactors"), *ENDS)
                 if heading_start(stream, stop, PART, n, c)]
        if len(typed) != 1:
            continue
        n, caption = typed[0]
        sources = [a for a, b, dest, title in links if dest == name and target <= a < b <= p
                   and qualify(title, PART, n, caption) and any(target <= start <= a < b <= end for start, end, _ in tables)]
        if not sources:
            continue
        revised[name] = [stop]
        moved.append(dict(raw=p, shifted=stop, item=n, backlink=target, source=min(sources)))
    return revised, sorted(moved, key=lambda x: (x["raw"], x["source"], x["item"]))


def first_printed(text, fragment):
    if fragment["words"] is None:
        return None
    earlier = []
    for pos, offset, part, num in headings(text):
        if not fragment["start"] <= pos <= fragment["stop"]:
            continue
        if num in dict(ENDS) and part in ("", PART) and valid_end(text, offset, num, FORM, "risk"):
            require(pos == fragment["stop"], "Intervening printed item")
            return dict(item=num, stop=pos, intervening=earlier)
        earlier.append([pos, part, num])
    require(False, "No printed risk ending")


def compare(stream, positions, links, text, section, nav, *, split=True):
    current = section["risk"]
    original = nav["risk"]
    printed = first_printed(text, current)
    changed, moves = destinations(stream, positions, links, split=split)
    if nav["same_projection"]:
        require(stream == "".join(text.split()), "Different text stream")
        offsets = position_map(text, [current["start"], current["stop"]] if printed else [])
        args = links, FORM, "risk", current, offsets
        require(original == check_one(stream, positions, *args), "Original navigation changed")
        revised = check_one(stream, changed, *args)
    else:
        require(original["status"] == "unmapped_projection", "Unexpected projection")
        offsets, revised = {}, original
    start = offsets[current["start"]] if printed and offsets else None
    stop = offsets[current["stop"]] if printed and offsets else None
    old_distance = original["end_target"]-stop if "end_target" in original else None
    relevant = [m for m in moves if m["raw"] in original.get("targets", []) or
                m["shifted"] == revised.get("end_target")]
    if revised != original:
        require(moves and printed and offsets, "Unsupported shift")
    if original["status"] == "both":
        require(revised == original, "Changed a previously verified boundary")
    gain = revised["status"] == "both" and original["status"] != "both"
    if gain:
        require(relevant and revised["end_item"] == printed["item"]
                and revised["end_target"] == stop and len(revised["targets"]) == 1
                and revised["targets"][0] < start and
                all(m["shifted"]-m["raw"] == len(LABEL) for m in relevant),
                "Recovered boundary lacks exact printed support")
    return dict(status=current["status"], words=current["words"], fragment=pin(current),
                digest=current.get("digest"), printed=printed, start=start, end=stop, gap=old_distance,
                original=original, revised=revised, moved=relevant, different=original != revised, gain=gain)


def interpret(body, ref, row, *, verified=None, sample=None):
    raw = projection(body, ref)
    section = measure(row, raw)
    text = raw["text"]
    nav = assess(body, text, section)
    if verified:
        old, revised = facts(body, row), facts(body, row, include_dei_2021=True)
        require(verified["terms"] == pin([section, nav, old]) and verified["identity"] == section["identity"]
                and sample["revised"] == pin(revised) and sample["risk"]["state"] == section["risk"]["status"]
                and sample["risk"]["linked"] == nav["risk"]["status"], "Different original terms or facts")
    args = (*navigation(body), text, section, nav)
    simple = compare(*args, split=False)
    result = compare(*args)
    require(not simple['gain'] or simple['revised'] == result['revised'], 'Split link displaced a verified boundary')
    result['single'] = simple
    return dict(input=pin(row), receipt=pin(ref), identity=section["identity"], cik=row["cik"],
                period=row["period"], accepted=row["accepted"], original_section=pin(section),
                original_navigation=pin(nav), **result)


def older(progress=False):
    entries, _ = inventories()
    refs = all_receipts(entries)
    original, other = find(entries)
    require(not other and len(original) == 461 and len(refs) == 482, "Changed earlier sample")
    output, stores = [], {}
    for k, key in sorted(refs.items()):
        row = entries[k]
        if row["form"] != FORM:
            continue
        folder = original[k][0] if k in original else PARTIAL
        if folder not in stores:
            stores[folder] = DataStore(folder)
        body, ref = receipt(folder, stores[folder], row)
        require(pin(row) == k and pin(ref) == key, "Changed prior receipt or identity")
        result = interpret(body, ref, row)
        output.append(result)
        if progress and (len(output) <= 2 or len(output) % 40 == 0):
            print("Earlier", len(output), flush=True)
    return output


def latest(progress=False):
    data = previous(ROOT / "verified", PROOFS[4])
    coverage = previous(ROOT / "coverage", COVERAGE)
    q = source_list()
    refs = {v["key"]: v["receipt"] for v in data["new"]}
    require(pin(q) == QUEUE and list(refs) == q["order"] and len(refs) == 122, "Unexpected original order")
    st = DataStore(ROOT)
    output = []
    for event, facts_record in zip(data["records"], coverage["records"], strict=True):
        require(pin(event) == facts_record["source"] and event["form"] == facts_record["form"], "Different pair")
        if event["form"] != FORM:
            continue
        for k, side, sample in zip(event["keys"], ("current", "earlier"), facts_record["samples"], strict=True):
            row = q["docs"][k]
            body, ref = receipt(ROOT, st, row)
            prior = event[side]
            require(row["form"] == FORM and k == sample["key"] == pin(row) == prior["input"] and
                    ref == refs[k] and pin(ref) == prior["receipt"], "Unexpected quarterly receipt")
            result = interpret(body, ref, row, verified=prior, sample=sample)
            output.append(dict(result, side=side, original_pair=pin(event), reviewed=pin(facts_record["after"])))
        if progress and (len(output) <= 2 or len(output) % 20 == 0):
            print("Current", len(output), flush=True)
    return output


def tally(rows):
    return dict(n=len(rows), issuers=len({r["cik"] for r in rows}),
                original=Counter(r["original"]["status"] for r in rows),
                revised=Counter(r["revised"]["status"] for r in rows),
                changes=sum(r["different"] for r in rows), recovered=sum(r["gain"] for r in rows),
                links=sum(len(r["moved"]) for r in rows),
                context=Counter(r["status"] for r in rows if r["gain"]),
                skipped=sum(bool(r["printed"] and r["printed"]["intervening"]) for r in rows))


def counts(rows):
    return {label: tally([r for r in rows if (r["status"] == "long") == long])
            for label, long in (("long", True), ("other", False))}


def first_pass(data):
    return [{**{k: v for k, v in r.items() if k != "single"}, **r["single"]} for r in data]


def check_stage(rows, proof):
    require(pin(first_pass(rows)) == proof, "Single backlink comparison changed")
    require(all(r["original"] == r["single"]["original"] and r["digest"] == r["single"]["digest"]
                for r in rows), "Changed printed fragment")


def manifest():
    return dict(host="quantitative", inputs=[QUEUE, PROOFS[4], COVERAGE], previous=list(SINGLE),
                quarterly=list(REVISED), outcomes_examined=False, **GUARDS)


def validate(prior, fresh):
    for data, earlier, key in zip((prior, fresh), SINGLE, REVISED, strict=True):
        check_stage(data, earlier)
        require(pin(data) == key, "Unverified quarterly review")
    require(len(prior) == 271 and len(fresh) == 88 and
            len({r["input"] for r in prior+fresh}) == len({r["receipt"] for r in prior+fresh}) == 359,
            "Quarterly samples overlap")
    long = [r for r in fresh if r["status"] == "long"]
    different = [r for r in long if r["gap"] is not None]
    require(len(long) == 21 and len(different) == 12 and min(r["gap"] for r in different) == 1081
            and max(r["gap"] for r in different) == 1488 and sum(r["gain"] for r in long) == 20
            and all(r["printed"] == dict(item="2", stop=r["printed"]["stop"], intervening=[]) for r in long),
            "Unexpected first printed item or navigation")
    return manifest()


def save_checked(proof, content):
    path = DESTINATION / (proof+".json")
    require(pin(content) == proof, "Unverified output")
    if not path.exists():
        write_json(path, content)
    require(previous(path.parent, proof) == content, "Changed saved output")


def report(*, save=False):
    prior, fresh = older(), latest()
    data = validate(prior, fresh)
    require(pin(data) == PROOF, "Changed navigation metadata")
    if save:
        for proof, content in zip((*REVISED, PROOF), (prior, fresh, data), strict=True):
            save_checked(proof, content)
    return dict(proof=PROOF, earlier=counts(prior), additional=counts(fresh), outcomes_examined=False, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
