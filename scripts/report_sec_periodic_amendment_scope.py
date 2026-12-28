"""Trace explicit amendment scope to original acceptance clocks. No rewritten historical text."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json

from scripts.report_sec_periodic_issuer_comparisons import (
    GUARDS, PROOF as COMPARISONS, REVIEW, ROOT, SOURCE, annual, clocks, inventory, pin, previous, require,
    verify_note, write_json,
)


LATER = {
    "0000007084-24-000051": ("10-K/A", 7084, "adm-20231231.htm", "restated_mdna_risk"),
    "0000007084-24-000052": ("10-Q/A", 7084, "adm-20240331.htm", "restated_mdna_risk"),
    "0000007084-24-000053": ("10-Q/A", 7084, "adm-20240630.htm", "restated_mdna_risk"),
    "0001193125-24-099218": ("10-K/A", 315293, "d718867d10ka.htm", "part_iii"),
    "0001193125-24-037988": ("10-Q/A", 829224, "d789711d10qa.htm", "trading_item_5"),
    "0000885725-24-000020": ("10-K/A", 885725, "bsx-20231231.htm", "audit_consent"),
    "0000886982-24-000012": ("10-K/A", 886982, "gs-20231231.htm", "exhibits"),
    "0001193125-24-119644": ("10-K/A", 1038357, "d807834d10ka.htm", "part_iii"),
    "0000950170-24-131914": ("10-K/A", 1121788, "grmn-20231230.htm", "related_parties"),
    "0001393612-24-000073": ("10-K/A", 1393612, "dfs-20231231.htm", "restated_mdna_risk"),
    "0001393612-24-000074": ("10-Q/A", 1393612, "dfs-20240331.htm", "restated_mdna"),
    "0001393612-24-000075": ("10-Q/A", 1393612, "dfs-20240630.htm", "restated_mdna"),
}
PROOF = "f819b51dc49e80318318b5eb4cc19d8381f4cae751d182b127cdd016820df20d"
INPUTS = [COMPARISONS, pin(REVIEW), pin(LATER)]


def occurrence(event, ref, change, original, current, item):
    early = ref["before_current"]
    acc = item["accession"]
    expected = REVIEW if early else LATER
    require(type(early) is bool and acc in expected and ref["source"] == pin(change), "Changed note or clock")
    form, cik, filename, scope = expected[acc]
    at = datetime.fromisoformat(change["accepted"])
    start = datetime.fromisoformat(original["accepted"])
    cut = datetime.fromisoformat(current["accepted"])
    require(at.tzinfo and start.tzinfo and cut.tzinfo and at > start and at != cut and early == (at < cut)
            and int(early) == ref["position"] and pin(current) == event["keys"][0]
            and pin(original) == event["keys"][ref["position"]] == change["original"]
            and item["report_date"] == original["period"] and item["primary_document"] == filename
            and int(item["cik"]) == change["cik"] == event["cik"] == original["cik"] == current["cik"] == cik
            and form == item["form"] == event["form"]+"/A" == original["form"]+"/A" == current["form"]+"/A"
            and acc not in (original["accession"], current["accession"]) and pin(item) == change["source"],
            "Dated SEC submission mismatch")
    if early:
        require(verify_note(item, change, original, current) in event["earlier"], "Different earlier scope")
    require(event["status"] is not None, "Unverified original filing")
    return dict(cik=cik, form=form, accession=acc, before=early, event=pin(event), original=pin(original),
                source=pin(change), accepted=at.isoformat(), current=cut.isoformat(), start=start.isoformat(),
                scope=scope, explicit_mdna=scope in ("restated_mdna", "restated_mdna_risk"),
                explicit_risk=scope == "restated_mdna_risk", both_original=event["status"]["both"],
                amended_text_substituted=False)


def inspect():
    doc = previous(ROOT / "issuer-comparisons", COMPARISONS)
    data, entries, quarterly = inventory()
    groups = {"10-K": annual(data["issuers"], entries), "10-Q": quarterly}
    indexed = {pin(note): note for group in groups.values() for note in group}
    require(len(indexed) == len(quarterly)+len(groups["10-K"]) == 26, "Changed amendments")
    results = []
    for event in doc["records"]:
        current = entries[event["keys"][0]]
        require(clocks(event["keys"], groups[event["form"]], current["accepted"]) == event["references"],
                "Different amendment linkage")
        for ref in event["references"]:
            change = indexed.pop(ref["source"])
            path = SOURCE / "submissions" / (str(change["cik"])+".json")
            item, = [v for v in json.loads(path.read_bytes())["rows"] if pin(v) == change["source"]]
            results.append(occurrence(event, ref, change, entries[change["original"]], current, item))
    require({r["accession"] for r in results} == REVIEW.keys() | LATER.keys() and len(results) == 19
            and len(indexed) == 7 and all(not r["original"] for r in indexed.values()),
            "Different 2024 report links")
    return dict(inputs=INPUTS, host="quantitative", records=results, unlinked=sorted(indexed),
                outcomes_examined=False, **GUARDS)


def stats(doc):
    rows = doc["records"]
    def summary(items):
        return dict(notes=len(items), issuers=len({r["cik"] for r in items}),
                    mdna=sum(r["explicit_mdna"] for r in items), risk=sum(r["explicit_risk"] for r in items),
                    original=sum(r["both_original"] for r in items),
                    explicit_joint=sum(r["both_original"] and (r["explicit_mdna"] or r["explicit_risk"])
                                       for r in items), scope=Counter(r["scope"] for r in items))
    return dict(all=summary(rows), before=summary([r for r in rows if r["before"]]),
                later=summary([r for r in rows if not r["before"]]), unlinked=len(doc["unlinked"]))


def report(*, save=False):
    doc = inspect()
    require(pin(doc) == PROOF, "Different amendment scope or timing")
    if save:
        path = ROOT / "amendment-scope" / (PROOF+".json")
        if not path.exists():
            write_json(path, doc)
        require(previous(path.parent, PROOF) == doc, "Unverified scope report")
    return dict(proof=PROOF, counts=stats(doc), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
