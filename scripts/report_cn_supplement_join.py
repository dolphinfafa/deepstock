"""Run two separate diagnostics on the original C1 histories after the source registers have been saved."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts import cn_comparative_repetition as repeats
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import DEFAULT, DATES, ROOT
from scripts.capture_cn_comparative_supplement import EXTRA
from scripts.cn_comparative_validation import ROLES, month
from scripts.cn_release_stream import DIGEST
from scripts.cn_supplement_comparison import conditional, difference, simulate, title_positions, variations
from scripts.report_cn_advanced_evidence import LOCKS, pin, require
from scripts.report_cn_comparative_join import CONTROL, agreement
from scripts.report_cn_comparative_register import validated
from scripts.report_cn_dated_repairs import AREA, load
from scripts.report_cn_supplement_sources import ALL, FOUR


def prepare(base, dated, *, title=None, september=None):
    require(bool(title) != bool(september) and all(DIGEST.fullmatch(v) for v in (dated, title or september)),
            "Supply one registered supplement and an original chronology")
    baseline = load(base / ROOT / "dated-fields", dated)
    require(not baseline["arithmetic_joined"] and pin(baseline["keys"]) == baseline["register"]
            and baseline["titles"] == DATES and len(baseline["records"]) == 17432,
            "Different original chronology")
    data = validated(base, baseline["keys"])
    fields, before, repetition = data["fields"], data["adjustments"]["records"], data["repetition"]["records"]
    shared = repeats.common_rows(base, fields)
    require(pin(shared) == data["repetition"]["positions"] and repeats.compare(fields["records"], shared) == repetition,
            "Different repeat positions")
    archive = load(base / ROOT / "dates", DATES)
    records = baseline["records"]
    for case, ref in zip(archive["records"], records, strict=True):
        require(ref == month(case, fields["records"], before, repetition), "Original month failed replay")
    if title:
        scope = EXTRA
        extra = load(base / ROOT / FOUR, title)
        require(extra["prior"] == fields["sources"]["additional"][1] and not before.keys() & extra["records"].keys(),
                "Unrelated source collection")
        positions = title_positions(base, extra)
        before = before | extra["adjustments"]
        dates = conditional(base)
    else:
        scope = "september"
        extra = load(base / ROOT / ALL, september)
        positions, dates = {}, {}
    papers, target, matches = variations(fields, shared, extra, positions, scope)
    trial, changes = simulate(records, archive["records"], dates, papers, before, matches, target)
    require({k: v for k, v in matches.items() if k not in target}
            == {k: v for k, v in repetition.items() if k not in target}, "Changed unrelated annual repetitions")
    packet = dict(scope=scope, original=dated, supplement=title or september, trial=pin(trial),
                  targets=sorted(target), matches=pin(matches), records=changes, arithmetic_joined=False, **LOCKS)
    return packet, records, trial


def summarize(changes):
    used = [(k, r) for x in changes for k, r in x["affected"].items()]
    return dict(histories=len(changes), exact_months=sum(bool(r["affected"]) for r in changes), uses=len(used),
                reports=len({r["path"] for _, r in used}), groups=Counter(c["group"] for c in changes),
                previous=Counter(c["original"] for c in changes), current=Counter(c["status"] for c in changes),
                roles={k: Counter(v["result"] for role, v in used if role == k) for k in ROLES},
                raw={k: Counter(v["raw"][-1] for role, v in used if role == k) for k in ROLES})


def report(base, dated, joined, *, title=None, september=None, save=False):
    require(DIGEST.fullmatch(joined), "Missing original arithmetic control")
    packet, old, later = prepare(base, dated, title=title, september=september)
    first = pin(packet)
    if save:
        require(persist(base / ROOT / "supplement-dated", packet) == first, "Changed dated check")
    complete = load(base / ROOT / "joined-fields", joined)
    original = load(base / AREA / "comparative-control", CONTROL)
    tags = agreement(old, original["records"])
    require(complete["cohort"] == dated and complete["source"] == CONTROL and complete["controls"] == tags
            and agreement(later, original["records"]) == tags, "Unrelated arithmetic population")
    opposite = {i for i, t in enumerate(tags) if t["result"] == "opposite"}
    changes = packet["records"]
    stats = dict(affected=summarize(changes), all_months=difference(old, later),
                 opposite=difference([old[i] for i in sorted(opposite)], [later[i] for i in sorted(opposite)]))
    require(stats["all_months"]["earlier"] == complete["summaries"]["all"]["levels"]["signed"]["support"]
            and stats["opposite"]["earlier"] == complete["summaries"]["opposite"]["levels"]["signed"]["support"],
            "Changed original signed decisions")
    result = dict(scope=packet["scope"], dated=first, original=joined, sign_control=CONTROL,
                  targets=len(packet["targets"]), combined_supplements=False, **stats, **LOCKS)
    key = pin(result)
    if save:
        require(persist(base / ROOT / "supplement-joined", result) == key, "Changed supplemental comparison")
    return dict(proof=key, **result)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--dated", required=True)
    cli.add_argument("--joined", required=True)
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--title")
    group.add_argument("--september")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
