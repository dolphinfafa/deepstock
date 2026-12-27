"""Record strictly earlier retained issuer evidence as a separate review, before the monthly comparison."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.cn_comparative_fields import DEFAULT, HELD_FIELDS, INVENTORY, ROOT, clean, load, pin, require
from scripts.cn_comparative_retained import describe, review
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_advanced_evidence import LOCKS


HELD_PROOF = "be5835fffb7dee6b59d54ddfdc959656e8fba144044ba25773bcf9eb635a9bda"


def support(papers, links):
    """Report eligibility of the already signed fields under a hypothetical name-only change. Never edit the fields."""
    matched = []
    for key, item in links.items():
        paper = papers[key]
        require(paper["publisher"] == "name_only" and not paper["anchors"]
                and [paper[k] for k in ("code", "period", "stamp", "label")] ==
                [item[k] for k in ("code", "period", "day", "title")]
                and bool(item["supports"]) == (item["result"] == "supported"), "Changed issuer inputs")
        if not item["supports"]:
            continue
        require(not item["absent"] and item["title"] == "unmarked" and not item["special"] and item["aliases"] == 1
                and item["evidence"]["supports"] == item["supports"] and not item["choices"]["warnings"]
                and not item["evidence"]["conflicts"] and paper["complete"], "Ineligible supplemental cover")
        simulated = dict(paper, publisher="earlier", anchors=item["supports"])
        if clean(simulated, "signed"):
            matched.append(simulated)
    return dict(current=len(matched), paired=sum(bool(r["combined"]["compared"]) for r in matched),
                before=sum(bool(r["combined"]["before"]) for r in matched),
                quarter=Counter(r["quarter"] for r in matched))


def sensitivity(papers, links):
    """Keep the full set and a subset where every selected cover was available and no other copy was missing."""
    complete = {p: r for p, r in links.items() if r["supports"] and not r["evidence"]["missing"]}
    return dict(all_held=len(complete), signed=support(papers, complete),
                rejected=Counter("directory" if r["result"] == "partial_directory" else "conflict"
                                 for r in links.values() if not r["supports"]
                                 and r.get("evidence", {}).get("supports")))


def measure(base, key):
    require(DIGEST.fullmatch(key), "Invalid source-only register")
    partial = key == HELD_FIELDS
    fields = load(base / ROOT / ("fields-held" if partial else "fields"), key)
    require(len(fields["records"]) == (1109 if partial else 12141)
            and set(fields["sources"]) == (INVENTORY.keys() - {"additional"} if partial else INVENTORY.keys())
            and not fields["provider_values_used"] and not fields["input_changes"], "Wrong source register")
    packet = review(base, fields)
    signed = support(fields["records"], packet["subjects"])
    return dict(packet, signed=signed, held=partial, provider_values_used=False, **LOCKS)


def report(base, fields=HELD_FIELDS, *, save=False):
    packet = measure(base, fields)
    proof = pin(packet)
    require(not packet["held"] or proof == HELD_PROOF, "Changed earlier cover result")
    if save:
        require(persist(base / ROOT / "retained-identity", packet) == proof, "Changed issuer review on disk")
    directory = "fields-held" if packet["held"] else "fields"
    papers = load(base / ROOT / directory, fields)["records"]
    return dict(proof=proof, fields=fields, held=packet["held"], signed=packet["signed"], **describe(packet),
                sensitivity=sensitivity(papers, packet["subjects"]),
                provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fields", default=HELD_FIELDS)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
