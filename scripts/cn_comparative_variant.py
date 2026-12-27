"""Compare one independently frozen C1 check to all original monthly roles without combining changes."""
from __future__ import annotations

from collections import Counter

from scripts import cn_comparative_repetition as repeats
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import DATES, ROOT
from scripts.cn_comparative_issuer import FIELDS
from scripts.cn_comparative_validation import CHOICES, LEVELS, ROLES, coverage, month
from scripts.cn_release_stream import DIGEST
from scripts.cn_supplement_comparison import delta, difference
from scripts.report_cn_advanced_evidence import LOCKS, pin, require
from scripts.report_cn_comparative_join import CONTROL, agreement, subsets
from scripts.report_cn_comparative_register import validated
from scripts.report_cn_dated_repairs import AREA, load
from scripts.report_cn_supplement_join import summarize


CURRENT = "abf7947427a279fab31457b7288a5630ff3117a7eb4e06ce132fc9c2e64c6231"
JOINED = "7ee833805aae80f5203d40ae02e1e11b3f79702f17b8c32d662931ddb035b3b6"
VARIANTS = ("extended_issuer", "paired_issuer", "income_positions", "unit_positions",
            "caption_direct", "caption_earlier", "printed_issuer", "stable_issuer")


def original(base):
    baseline = load(base / ROOT / "dated-fields", CURRENT)
    require(not baseline["arithmetic_joined"] and pin(baseline["keys"]) == baseline["register"]
            and baseline["titles"] == DATES and len(baseline["records"]) == 17432, "Wrong dated baseline")
    data = validated(base, baseline["keys"])
    fields, prior, matches = data["fields"], data["adjustments"]["records"], data["repetition"]["records"]
    shared = repeats.common_rows(base, fields)
    require(pin(fields) == FIELDS and pin(shared) == data["repetition"]["positions"]
            and repeats.compare(fields["records"], shared) == matches and not matches, "Changed repeat controls")
    archive = load(base / ROOT / "dates", DATES)
    for case, row in zip(archive["records"], baseline["records"], strict=True):
        require(month(case, fields["records"], prior, matches) == row, "Unreproducible original role")
    return baseline["records"], archive["records"], fields["records"], prior, shared


def unchanged(old, new, *, issuer):
    """Keep every date, row choice and prior adjustment. A cover cannot supply any financial reading."""
    require(all(old[k] == new[k] for k in ("history", "group", "source", "cutoff", "pair", "symbol", "order",
                                          "reorganization")), "Changed underlying observation")
    for role in ROLES:
        a, b = old["roles"][role], new["roles"][role]
        require(all(a[k] == b[k] for k in ("period", "stamp", "paths", "state")), "Changed period or publication")
        for which in CHOICES:
            first, last = a[which], b[which]
            require(first["paths"] == last["paths"] and first["before"] == last["before"]
                    and (not issuer or first.get("raw") == last.get("raw"))
                    and (issuer or first["status"][0] == last["status"][0]), "Changed role or native amount")
            if first == last:
                continue
            require(len(first["paths"]) == 1 and all(x == y or x == ("identity" if issuer else "no_shared_column")
                    for x, y in zip(first["status"], last["status"], strict=True)),
                    "A separate warning or supported value was overwritten")
    for level in LEVELS:
        require(not coverage(old, level)["exact"] or coverage(new, level)["exact"], "Lost earlier support")


def simulate(dataset, papers, positions, targets, *, issuer):
    old, cases, original_papers, prior, shared = dataset
    require(papers.keys() == original_papers.keys() == positions.keys() == shared.keys()
            and {k for k, r in papers.items() if r != original_papers[k]} == targets
            and {k for k, r in positions.items() if r != shared[k]} == (set() if issuer else targets),
            "Unexpected paper or changed position")
    matches = repeats.compare(papers, positions)
    require(not issuer or not matches, "An identity cover changed a financial position")
    updated, checks = [], []
    for row, case in zip(old, cases, strict=True):
        trial = month(case, papers, prior, matches)
        updated.append(trial)
        if not any(targets.intersection(t[4]) for t in case[4].values()):
            require(dict(trial, repeated=row["repeated"]) == row, "Another observation changed")
            if row == trial:
                continue
        unchanged(row, trial, issuer=issuer)
        affected = delta(row, trial, targets)
        checks.append(dict(symbol=row["symbol"], cutoff=row["cutoff"], pair=row["pair"], earlier=pin(row),
                           later=pin(trial), affected=affected, original=row["joint"][-1], status=trial["joint"][-1],
                           group=trial["group"], repeats=trial["repeated"]))
    return updated, checks, matches


def comparison(base, dataset, key, variant, papers, positions, targets, *, save=False, include_packet=False):
    require(variant in VARIANTS and DIGEST.fullmatch(key), "Unknown source check")
    old = dataset[0]
    updated, changes, matches = simulate(dataset, papers, positions, targets, issuer=variant.endswith("_issuer"))
    packet = dict(scope=variant, original=CURRENT, source=key, trial=pin(updated), targets=sorted(targets),
                  matches=matches, records=changes, arithmetic_joined=False, **LOCKS)
    proof = pin(packet)
    if save:
        require(persist(base / ROOT / "supplement-dated", packet) == proof, "Changed dates")
    complete = load(base / ROOT / "joined-fields", JOINED)
    controls = load(base / AREA / "comparative-control", CONTROL)
    tags = agreement(old, controls["records"])
    require(complete["cohort"] == CURRENT and complete["source"] == CONTROL and complete["controls"] == tags
            and agreement(updated, controls["records"]) == tags, "Changed controls")
    results = {}
    for (k, a), (other, b) in zip(subsets(old, tags), subsets(updated, tags), strict=True):
        require(k == other and len(a) == len(b), "Changed denominator")
        if k in ("all", "opposite"):
            stats = difference(a, b)
            require(stats["earlier"] == complete["summaries"][k]["levels"]["signed"]["support"]
                    and not stats["changes"]["lost"], "Original coverage changed")
            results[k] = stats
        elif k in ("date_gaps", "transition", "split_day"):
            require(not any(coverage(r, "signed")["exact"] for r in b), "A negative date control passed")
    lookup = {(r["symbol"], r["cutoff"]): t["result"] for r, t in zip(old, tags, strict=True)}
    high = [r for r in changes if lookup[r["symbol"], r["cutoff"]] == "opposite"]
    summary = dict(scope=variant, targets=len(targets), dates=proof, original=JOINED, control=CONTROL, source=key,
                   affected=summarize(changes), opposite_affected=summarize(high), comparisons=results,
                   repeats=len(matches), changed=Counter(r["status"] for r in changes if r["earlier"] != r["later"]),
                   combined_supplements=False, **LOCKS)
    if save:
        require(persist(base / ROOT / "supplement-joined", summary) == pin(summary), "Changed comparison")
    result = dict(proof=pin(summary), **summary)
    return (result, packet) if include_packet else result
