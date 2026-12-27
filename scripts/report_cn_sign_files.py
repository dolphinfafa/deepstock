"""Reconcile 55 open sign pairs. Select public documents by identity and publication without testing values."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_prior_documents import PAPERS
from scripts.cn_comparative_index import classify, single_cause
from scripts.cn_comparative_titles import directory_symbol
from scripts.cn_prior_sample import EXTRA, PRIOR as OBSERVATIONS, open_register
from scripts.cn_release_stream import DIGEST, day, roles
from scripts.report_cn_comparative_index import INDEX, REGISTER, verify
from scripts.report_cn_comparative_replay import CONTROL, observe
from scripts.report_cn_component_grid import GRID, grid
from scripts.report_cn_component_profiles import TERMS, conditions
from scripts.report_cn_component_terms import (
    ANCHORS, EXPECTED, PERIODS, PRIOR, ROOT, SECTION, by_key, load,
)
from scripts.report_cn_prior_inventory import EXCEPTIONS
from scripts.report_cn_prior_matches import PROOFS
from scripts.report_cn_prior_sources import active
from scripts.report_cn_turnover_suspensions import SAFETY
from scripts.report_cn_turnover_windows import AREA, DEFAULT, pin, require

FOLDER = "cn-sign-documents-20261227"
INVENTORY = "18b3d7d32f1a1f040ccc641aabaf93d9ad3664f2c77bd8d5069c0b7c2bc14ea4"
ORIGINALS = {
    "server": "08e3173e1d5a7e7d150b29c42f8e12938acf163ed27fc912e024451a2a92de72",
    "quantitative": "5caf8a8a61068e035f5302c5d57a0f2fd0438d9af1f2428db98b7b0ba290c000",
}
RECORDS = [GRID, TERMS, CONTROL, OBSERVATIONS, PRIOR, REGISTER, EXPECTED]
COLUMNS = {"interim": "prior", "annual": "intervening", "current": "current", "comparison": "comparison"}


def membership(entries, observations, tested):
    """Match both populations before selecting the two historical subsets."""
    signed = by_key(tested, "issuer", 19068)
    older = {(r["item"][0], r["item"][6]): r for r in observations}
    require(len(older) == len(observations) == len(signed), "Duplicate or missing earlier term")
    retain, totals = {}, Counter()
    for code, cut, _, evidence in entries:
        if not evidence:
            continue
        key = code, cut
        marker = signed.pop(key)
        history = older.pop(key)
        family, change, state, before, pair = evidence
        require(marker["pair"] == pair == pin(history["item"][:6]) and marker["state"] == family
                and marker["result"] == change, "Changed component or trailing result")
        totals[family, state == "open"] += 1
        if change == "opposite":
            totals["different_sum"] += 1
            if state == "open":
                require(not before and marker["order"] == "same", "Unexpected explicit or split record")
                retain[key] = marker, history
    require(not signed and not older and totals == {
        ("different", False): 9427, ("different", True): 8005, ("opposite", False): 853,
        ("opposite", True): 640, ("ambiguous", True): 143, "different_sum": 504,
    }, "Changed income comparison population")
    require(len(retain) == 224 and len({c for c, _ in retain}) == 45
            and len({m["pair"] for m, _ in retain.values()}) == 55, "Different unresolved pairs")
    return retain


def attribution(record):
    code, prior, old_date, old, later_date, changed, cut, role, current, stamp, _ = record["item"]
    periods = roles(current)
    require(periods.get("interim") == prior and role == "interim" and old != changed
            and old_date <= later_date == stamp < day(cut) <= "20201130", "Incorrect dated comparison")
    positions = {}
    for name, source in COLUMNS.items():
        history = record[source]
        date, value, kind, _ = active(history[-1])
        period = current if name == "comparison" else periods[name]
        require(day(period) < day(date) < cut and DIGEST.fullmatch(value)
                and [r[0] for r in history] == sorted({r[0] for r in history}), "Incorrect release sequence")
        positions[name] = dict(period=period, date=date, amount=value, kind=kind, versions=pin(history))
    a, b, c = (positions[k] for k in ("interim", "current", "comparison"))
    require((a["date"], a["amount"], b["date"], c["date"], c["amount"], c["kind"]) ==
            (old_date, old, stamp, later_date, changed, "4"), "Different comparison cells")
    return positions


def prior_sources(base, identities):
    refs, supplemental = {}, set()
    for _, (key, _, proof) in PROOFS.items():
        packet = open_register(base / PAPERS / "readings", key)
        require(pin(packet["ledger"]) == proof, "Changed original ledger")
        for path, (digest, _, _) in packet["ledger"].items():
            if Path(path).name in EXCEPTIONS:
                require(path not in identities, "A later notice entered the original report list")
                supplemental.add(Path(path).name)
                continue
            row, identity = packet["records"][path], identities[path]
            require(path not in refs and row["source"] == digest and (row["code"], row["period"]) ==
                    (identity["code"], identity["period"]), "Changed public entry")
            refs[path] = [row["code"], row["period"], identity["day"], digest, identity["title"]]
    require(supplemental == EXCEPTIONS.keys() and refs.keys() == identities.keys(), "Unmatched earlier originals")
    return refs


def bind(record, row, linked, refs, files):
    positions = attribution(record)
    code, cut = record["item"][0], record["item"][6]
    for name, r in positions.items():
        if linked:
            if name == "annual":
                # The previous two-term experiment made no statement about this role.
                continue
            entry = row["version"]["prior" if name == "interim" else name]
            exact = entry["own"]
            visible = entry["dates"]
            require(all(d < cut for d in visible), "Future version in the dated ledger")
            problem = row[{"interim": "prior", "current": "current", "comparison": "later"}[name]]
        else:
            entry = row["roles"][name]
            exact, visible, problem = entry["exact"], entry["visible"], entry["problems"]
            require((r["period"], r["date"]) == (entry["period"], entry["stamp"]) and
                    all(refs[p][2] < cut for p in visible), "Changed fiscal role or visible documents")
        labels = []
        require(len(exact) == len(set(exact)), "Repeated exact filing")
        for path in exact:
            owner, period, stamp, sha, title = refs[path]
            require(owner == directory_symbol(code, stamp) and period == r["period"]
                    and stamp == r["date"] == path[10:20].replace("-", "") and DIGEST.fullmatch(sha),
                    "Changed source, period, symbol or publication day")
            public = [owner, period, stamp, sha]
            require(files.setdefault(path, public) == public, "Contradictory original")
            labels.append(title)
        r.update(originals=exact, labels=labels, earlier_test=problem, timeline=visible)
    require(positions["current"]["originals"] == positions["comparison"]["originals"],
            "Current and comparative must use the same release")
    return positions


def check_counts(rows):
    result = {}
    for group, n, pairs in (("four", 127, 31), ("linked", 97, 24)):
        subset = [r for r in rows if r["scope"] == group]
        require(len(subset) == n and len({r["pair"] for r in subset}) == pairs, "Changed sign control")
        result[group] = dict(months=n, pairs=pairs, companies=len({r["symbol"] for r in subset}),
                             quoted_normal=sum(r["quoted_normal"] for r in subset),
                             reasons=Counter(r["cause"] for r in subset),
                             single=Counter(r["obstacles"] for r in subset if r["obstacles"]))
    require(result["four"]["quoted_normal"] == 123 and result["linked"]["quoted_normal"] == 62,
            "Changed diagnostic membership")
    return result


def audit(base, *, rebuild=False):
    original = load(base / ROOT / INDEX, REGISTER)
    verify(original)
    templates = by_key(original["records"], "symbol", 17432)
    reports = {p: [r["code"], r["period"], r["stamp"], r["source"], r["label"]]
               for p, r in original["documents"].items()}
    later = by_key(load(base / ROOT / SECTION, EXPECTED)["records"], "symbol", 17432)
    former = open_register(base / ANCHORS / "linked", PRIOR)
    partial = {(r["item"][0], r["item"][6]): r for r in former["records"]}
    prior = prior_sources(base, former["identity"])
    require(templates.keys() == later.keys() and not templates.keys() & partial.keys()
            and len(partial) == len(former["records"]) == 1636, "Overlapping or missing original cohorts")
    checked = observe(base) if rebuild else load(base / PERIODS / "comparative-control", CONTROL)
    require(pin(checked) == CONTROL, "Changed accounting arithmetic")
    selection = membership(load(base / AREA / "component_terms", TERMS)["records"],
                           open_register(base / EXTRA.name / "review", OBSERVATIONS)["records"], checked["records"])
    population = grid(base)["entries"]
    focused = conditions(population)["normal_quoted"]
    mask = {(c, d): bool(focused[i]) for i, (c, d, *_) in enumerate(population) if (c, d) in selection}
    files, output = {}, []
    for key, (marker, r) in sorted(selection.items()):
        if marker["state"] == "opposite":
            entry = partial[key]
            require(not entry["supported"] and entry["item"] == r["item"], "Wrong linked sample")
            positions = bind(r, entry, True, prior, files)
            family, cause, detail = "linked", entry["own"], None
        else:
            entry = templates[key]
            require(entry["state"] == later[key]["state"] == "open"
                    and marker["pair"] == entry["pair"] == later[key]["pair"], "Wrong four-role sample")
            positions = bind(r, entry, False, reports, files)
            family, cause, detail = "four", classify(entry), single_cause(entry, original["documents"])
        output.append(dict(symbol=key[0], cutoff=key[1], pair=marker["pair"], quoted_normal=mask.pop(key),
                           scope=family, cause=cause, obstacles=detail, positions=positions,
                           source=pin(entry), version=marker["version"]))
    require(not mask and pin(files) == INVENTORY and len(files) == 139, "Changed requested public documents")
    return dict(sources=RECORDS, documents=files, records=output, summary=check_counts(output), **SAFETY)


def report(base, *, save=False, rebuild=False):
    result = audit(base, rebuild=rebuild)
    path = base / FOLDER / "selection"
    if save:
        require(persist(path, result) == pin(result), "Different frozen request")
    return dict(proof=pin(result), files=len(result["documents"]), **result["summary"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--rebuild", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
