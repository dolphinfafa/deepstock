"""Match dated provider rows to originals for each fixed comparison, without choosing a version or a flag."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_documents import ADDITIONAL, EXISTING, PAPERS
from scripts.cn_prior_fields import count
from scripts.cn_prior_receipts import flags, identities, merge, obstacle
from scripts.cn_prior_sample import PRIOR, days, groups, sample
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_prior_inventory import EXCEPTIONS, INVENTORY, directory
from scripts.report_cn_prior_sources import active
from scripts.report_cn_statement_evidence import require

PROOFS = {
    "server": ("9914b9c5114199a3f1648a8473edcd98c1ca2c95631f28e25a746504abf4d88c", EXISTING,
               "8cf65d3d67199fc413e0946aa3398c7a5542c95104e532ad936a45e40a5e59cf"),
    "quantitative": ("5fbd0a26fdbd57c1175a94085fe6970d95bdc58f9ee0f8d41668468af1c1deca", ADDITIONAL,
                     "4e163be3df33c2c802ebff9c796549abac78a970bbb91babeb82ebd344bf0462"),
}


def lookup_day(publications, code, period, stamp, cutoff):
    return days(publications.get((code, period), {}), stamp, cutoff)


def term(paths, records, identity, token, *, strict=True):
    reason = obstacle(paths, records, identity, strict=strict)
    if reason:
        return reason
    return "match" if any(c[2] == token for c in records[paths[0]]["common"]) else "different"


def indicator(marks, value):
    return "+".join(sorted(f for f, _, v in marks if value and v == value and len(v) == 64)) or "none"


def evidence(paths, records, identity, current, old, marks, *, strict=True):
    """Require current and comparative on one row. A prior-year amount on another row cannot complete it."""
    blocked = obstacle(paths, records, identity, strict=strict)
    if blocked:
        return dict(state=blocked, match="none", before="none", pages=[], compatible=False)
    key, = paths
    fields = records[key]["common"]
    present = [r for r in fields if r[2] == current]
    rows = [r for r in present if r[3]]
    if not rows:
        return dict(state="no_comparison" if present else "different_current",
                    match="none", before="none", pages=[], compatible=False)
    reported = {r[3] for r in rows}
    original = {r[4] for r in rows if r[4]}
    require(len(reported) == 1 and len(original) <= 1, "Unresolved common cells")
    value, = reported
    before = next(iter(original), None)
    mark = indicator(marks, value)
    prior = indicator(marks, before)
    if value == old:
        state = "earlier_candidate" if mark != "none" else "earlier_only"
    elif mark != "none":
        state = ("other_no_before" if before is None else "other_explicit" if before == old
                 else "other_different_before")
    else:
        state = "outside"
    return dict(state=state, match=mark, before=prior, before_is_original=before == old,
                pages=[r[:2] for r in rows], compatible=state in ("other_explicit", "other_no_before"))


def joint(earlier, current, proof, *, same_day):
    if not same_day:
        return "different_publications"
    if earlier != "match":
        return "prior_" + earlier
    if current != "match":
        return "current_" + current
    return proof["state"]


def dated(prior, current, comparison, records, identity, earlier_token, now_token, marks, *, strict=True):
    earlier = term(prior, records, identity, earlier_token, strict=strict)
    now = term(current, records, identity, now_token, strict=strict)
    check = evidence(comparison, records, identity, now_token, earlier_token, marks, strict=strict)
    same_day = (current == comparison)
    names = [identity[paths[0]]["name"] if len(paths) == 1 else None for paths in (prior, current)]
    link = "unresolved" if not all(names) else "same" if names[0] == names[1] else "different"
    roles = [identity[paths[0]]["status"] if len(paths) == 1 else "unknown" for paths in (prior, current)]
    return dict(earlier=earlier, now=now, check=check, names=link, identity=roles,
                result=joint(earlier, now, check, same_day=same_day),
                different=same_day and earlier == now == "match" and check["compatible"])


def observation(row, publications, records, identity):
    item, marks = row["item"], row["marks"]
    symbol, period, old_day, previous, changed_day, selected, end, _, current, now_day, _ = item
    code = symbol[:6]
    stamp, token, *_ = active(row["current"][-1])
    require(stamp == now_day and len(token) == len(previous) == 64, "Inconsistent current amount")
    original = lookup_day(publications, code, period, old_day, end)
    later = lookup_day(publications, code, current, now_day, end)
    comparative = lookup_day(publications, code, current, changed_day, end)
    require(later["dates"] == comparative["dates"], "Inconsistent same-period directory")
    options = dict(prior=original, current=later, comparison=comparative)
    paths = [o["own"] for o in options.values()]
    strict = dated(*paths, records, identity, previous, token, marks)
    loose = dated(*paths, records, identity, previous, token, marks, strict=False)
    if now_day != changed_day:
        for outcome in (strict, loose):
            outcome.update(result="different_publications", different=False)
    controls = {}
    for version in ("first", "latest"):
        controls[version] = dated(original[version], later[version], later[version],
                                  records, identity, previous, token, marks)
    visible = [p for when, book in ((period, original), (current, later))
               for d in book["dates"] for p in publications[code, when][d]]
    support = strict["different"]
    explicit = strict["result"] == "other_explicit"
    candidate = strict["check"]["match"] if strict["earlier"] == "match" and now_day == changed_day else "none"
    attr = row["attributes"]
    return dict(item=item, group="opposite" if attr["state"] == "opposite" else "ambiguous",
                state=attr["state"], annual=attr["annual_dates"], clock=attr["clock"], version=options,
                observed=strict, amounts=loose, alternatives=controls, own=strict["result"],
                relaxed=loose["result"], prior=strict["earlier"], current=strict["now"],
                later=strict["check"]["state"], flag=candidate, supplier=attr["flags"],
                earlier_flag=attr["matches_original"], first=controls["first"]["result"],
                latest=controls["latest"]["result"], supported=support, both_direct=support and
                strict["identity"] == ["direct", "direct"], same_legal=support and strict["names"] == "same",
                explicit=explicit, explicit_same_legal=explicit and strict["names"] == "same",
                exact_earlier=strict["result"] == "earlier_candidate",
                printed_both=explicit and strict["check"]["before"] != "none",
                loose_support=loose["different"], names=strict["names"],
                tied=any(len(s) > 1 for s in paths), cancelled=any(identity[p]["title"] == "cancelled" for p in visible),
                updated=any(o["revisions"] for o in options.values()),
                stable_own=support and not any(o["revisions"] for o in options.values()),
                late_match=not support and controls["latest"]["different"],
                selected_unique=len(selected) == 64)


FIELDS = ("state", "clock", "prior", "current", "later", "own", "relaxed", "first", "latest", "flag",
          "supplier", "earlier_flag", "annual", "supported", "explicit", "exact_earlier", "printed_both",
          "loose_support", "names", "same_legal", "explicit_same_legal", "both_direct", "tied", "cancelled",
          "updated", "stable_own", "late_match")


def combine(rows, entries, records, extra=()):
    identity, publications = identities(entries, records, EXCEPTIONS, extra)
    observations = [observation(r, publications, records, identity) for r in rows]
    require(len(identity) == 926 and len(publications) == 877 and len(observations) == 1636, "Different coverage")
    return dict(identity=identity, records=observations)


def summarize(result, readings):
    data = result["records"]
    return dict(coverage=groups(data, FIELDS), identity=flags(result["identity"]),
                documents=count({k: readings[k] for k in result["identity"]}),
                excluded=Counter(d["status"] for k, d in readings.items() if k not in result["identity"]),
                proof=pin(result))


def report(base=DEFAULT.parent, save=False):
    rows = sample(base)
    entries, storage, _ = directory(base)
    versions = {k: v[-1] for k, v in storage.items() if v[-1]}
    summary = {}
    for key, use in (("original", False), ("supplemental", True)):
        readings = merge(base / PAPERS, PROOFS, entries, versions, use)
        item = combine(rows, entries, readings)
        packet = dict(item, inventory=INVENTORY, originals=PRIOR, supplemental=use,
                      proofs={k: v[0] for k, v in PROOFS.items()},
                      strategy_input_approved=False, holdout_locked=True, returns_examined=False)
        if save:
            persist(base / PAPERS / "linked", packet)
        summary[key] = summarize(packet, readings)
    return dict(summary, strategy_input_approved=False, holdout_locked=True, returns_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.save), sort_keys=True))
