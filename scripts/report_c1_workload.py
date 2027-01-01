"""Size the conditional C1 document queue in memory. No acquisitions or repairs."""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json

import numpy as np

from deepstock.data.cn_panel import MAINLAND
from deepstock.research.portfolio.adapters.cn import CODE_CHANGES, exchange_symbol
from scripts.cn_comparative_issuer import ROOT as COMPARATIVE, FIELDS
from scripts.cn_development_sources import ADVANCED, PHYSICAL, EARLIER, STRICT
from scripts.report_c1_cost_check import BASELINE, POLICY, direct_cases, pinned
from scripts.report_c1_materiality import (
    ROOT, SOURCE, QUESTIONS, amount, calendar, difference, inputs, load, masks, path, read, require,
)
from scripts.report_cn_development_evidence import INCOME, RESULT, TARGET, verify
from scripts.report_cn_development_income import verify_identity
from scripts.report_cn_monthly_overlap import EVIDENCE
from scripts.report_cn_primary_evidence import AUDIT, DESTINATION
from scripts.report_cn_statement_evidence import filings, read_revisions
from scripts.report_cn_turnover_suspensions import CALENDAR, FOLDER, PUBLIC, intervals, open_register
from scripts.report_cn_turnover_windows import HALT, LABELS, OFF, POSITIVE, ZERO


PLAN = "3934f743758f6e5b3d91b062b594809af5e5974766dd0c772812da3395714bbf"
SCREEN = "8fd678309f750890e884e42dee5cf6d63c6450ec652d6bb7d12c95109cb6f43c"


def sample(book, seed):
    require(book.shape[0] == 108 and (book.sum(1) == 20).all(), "Wrong E book")
    draw = np.argwhere(book)[np.random.default_rng(seed).choice(2160, 100, replace=False)]
    return {tuple(row) for row in draw}, sha256(draw.astype("<i8").tobytes()).hexdigest()


def audit_index():
    folder = ROOT / EVIDENCE.name
    originals = filings(evidence=folder)
    revisions = read_revisions(originals, evidence=folder)
    return {(c, period, row["publication"], row["amount_sha256"])
            for (c, period), first in originals.items()
            for row in [first, *revisions.get((c, period), [])]}


def summarize(keys, chains, archive):
    uses = [term for key in keys for term in chains[key]]
    unique = set(uses)
    return {
        "issuer_months": len(keys), "issuers": len({c for c, _ in keys}),
        "term_uses": len(uses), "unique_terms": len(unique),
        "issuer_publication_days": len({(c, stamp) for c, _, stamp, _ in unique}),
        "matched_uses_in_old_index": sum(t in archive for t in uses),
        "unmatched_unique_in_old_index": len(unique - archive),
        "complete_in_old_index": sum(set(chains[k]) <= archive for k in keys),
    }


def related_terms(source, reviews, updated):
    """Reuse exact search keys from other dated reviews, never their admission status."""
    leads = set()
    for n, (_, _, level, _) in reviews.items():
        code, cutoff, idx = source["records"][n]
        finding = updated.get((code, cutoff), level)
        if finding not in {"advanced_clear", "advanced_exact", "advanced_amounts",
                           "primary_pair", "primary_amounts", "same_day", "same_day_tie"}:
            continue
        state = source["states"][idx][1]
        verify_identity(code, cutoff, state)
        for _, p, stamp, token, *_ in state[1]["joined"]:
            require(p < stamp < cutoff, "Missing original search key")
            leads.add((code, p, stamp, token))
    return leads


def queue_size(keys, chains, archive, leads):
    unique = {term for key in keys for term in chains[key]}
    indexed = archive | leads
    left = unique - indexed
    return {
        "extra_keys_with_leads": len((unique - archive) & leads),
        "outside_both_indexes": len(left),
        "issuer_days_outside_both": len({(c, stamp) for c, _, stamp, _ in left}),
        "issuers_outside_both": len({c for c, *_ in left}),
        "chains_with_all_keys_indexed": sum(set(chains[k]) <= indexed for k in keys),
    }


def document_index():
    """Index only the current-period field of each paper, never a later comparative."""
    comparative = load(ROOT / COMPARATIVE / "fields", FIELDS)["records"]
    advanced = load(ROOT / ADVANCED / "physical", PHYSICAL)["papers"]
    preceding = load(ROOT / EARLIER / "strict", STRICT)["papers"]
    require(len(comparative) == 12141 and len(advanced) == 2207, "Document indexes changed")
    values = {}
    for reports in (comparative, advanced, preceding):
        for row in reports.values():
            key = row["code"], row["period"], row["stamp"]
            require(len(key[0]) == 6 and key[0].isdigit(), "Unexpected paper identifier")
            value = row["combined"]["current"] if reports is comparative else row["value"]
            values.setdefault(key, set()).add(value)
    return values


def paper_key(term):
    """The paper uses the six-digit ticker on the publication date."""
    code, period, stamp, _ = term
    require(MAINLAND.fullmatch(code) and code not in CODE_CHANGES, "Unexpected master identifier")
    return exchange_symbol(code, stamp)[:6], period, stamp


def index_control(source, documents):
    """Check the join on all dated development fields before reporting any gaps."""
    terms = {(state[0], p, d, t) for _, state in source["states"]
             for _, p, d, t, *_ in state[1]["joined"] if d and t}
    keys = {paper_key(term): term for term in terms}
    require(len(keys) == len(terms), "Ambiguous current-period control")
    hits = keys.keys() & documents.keys()
    matches = sum(keys[k][3] in documents[k] for k in hits)
    require(matches > 0, "Document and income indexes do not match")
    return dict(document_keys=len(documents), development_keys=len(terms),
                dated_matches=len(hits), amount_matches=matches)


def remaining_work(keys, chains, known, documents):
    needed = {term for k in keys for term in chains[k]} - known
    exact = {term for term in needed if term[3] in documents.get(paper_key(term), ())}
    missing = {term for term in needed if paper_key(term) not in documents}
    return {
        "extra_amount_leads": len(exact),
        "same_issuer_period_and_date_without_amount_match": len(needed - missing - exact),
        "without_document_lead": len(missing),
        "without_amount_lead": len(needed - exact),
        "distinct_issuer_days_without_amount_lead": len({(c, d) for c, _, d, _ in needed - exact}),
    }


def disclosure_priorities(shared, earnings, provisional, chains, known, documents):
    """Assign each original once. Keep individual keys in memory on the archive host."""
    require(shared <= earnings, "Unexpected E terms")
    uses = Counter(term for k in earnings | provisional for term in chains[k])
    seen, groups = set(), {}
    for name, group in (("both_books", shared), ("remaining_A", earnings - shared),
                        ("provisional_audit_only", provisional)):
        terms = {term for k in group for term in chains[k]} - seen
        seen.update(terms)
        pending = [t for t in terms if t not in known and t[3] not in documents.get(paper_key(t), ())]
        groups[name] = dict(terms=len(terms), uses=sum(uses[t] for t in terms),
                            reused_terms=sum(uses[t] > 1 for t in terms),
                            without_amount=len(pending),
                            without_document=sum(paper_key(t) not in documents for t in pending),
                            outstanding_by_period_end=dict(Counter(t[1][4:] for t in pending)))
    require(seen == uses.keys(), "Missing filing references")
    return groups


def market_work(x, cells, days, cuts, axis, states):
    register = {(r["issuer"], r["cutoff"]): r
                for r in load(ROOT / SOURCE / "register", QUESTIONS)["records"]
                if r["group"] == "market"}
    reasons, history, shared = Counter(), {}, set()
    folder = ROOT / FOLDER / "review"
    clocks = intervals(days, axis, states, open_register(folder, CALENDAR), open_register(folder, PUBLIC))
    spells, issuer_reasons = set(), set()
    activity_months = 0
    for i, j in cells:
        code, cutoff = axis[j][0], days[cuts[i]]
        issue = register.get((code, cutoff))
        require(bool(issue) or x["strict"][i, j] or x["status_unknown"][i, j],
                "Unexplained market exception")
        if issue:
            reasons[issue["reason"]] += 1
            issuer_reasons.add((code, issue["reason"]))
            for item in issue["days"]:
                require(days[cuts[i] - item["age"]] == item["day"] <= cutoff,
                        "Misdated market evidence")
                shared.add((code, item["day"]))
        if not x["dated"][i, j]:
            activity_months += 1
            for d in range(cuts[i] - 249, cuts[i] + 1):
                state = states[d, j]
                if state not in (POSITIVE, ZERO, HALT, OFF):
                    history[code, days[d]] = LABELS[state]
                    require((d, j) in clocks and clocks[d, j][1] < cutoff,
                            "Listing absence lacks an earlier issuer notice")
                    spells.add(clocks[d, j][0])
    return {
        "market_by_reason": dict(reasons), "market_issuer_days": len(shared),
        "market_issuer_reason_pairs": len(issuer_reasons), "listing_intervals_with_notices": len(spells),
        "missing_activity_months": activity_months, "activity_issuer_days": dict(Counter(history.values())),
        "distinct_issuer_days": len(shared | history.keys()),
        "status_unknown": sum(int(x["status_unknown"][k]) for k in cells),
    }


def report():
    pinned("docs/research/c1-workload-plan-20270101.md", PLAN)
    result = json.loads(pinned("docs/research/c1-cost-counts-20270101.json", SCREEN))
    require(result["cost_screen_pass"] and result["document_days_available"] == 2, "Cost stop")
    baseline = json.loads(pinned("docs/research/c1-h7-counts-20261228.json", BASELINE))
    seed = json.loads(pinned("config/cn_monthly_c1_v2.json", POLICY))["audit_seed"]
    x = inputs()
    before, wide = path(x, False), path(x, True)
    cleared, counts = direct_cases(x, wide)
    assumed = path(x, cleared)
    require(counts == result["direct_scope"] and all(
        difference(assumed[k], wide[k]) == result["books"][k]["conditional"] and
        difference(before[k], wide[k]) == result["books"][k]["baseline"] for k in ("A", "E")),
        "Cost screen did not reproduce")
    prior, draw = sample(before["E"], seed)
    require(draw == baseline["c1"]["audit"]["draw"], "Prior sample differs")
    provisional, _ = sample(assumed["E"], seed)
    direct = {tuple(pair) for pair in np.argwhere(cleared)}
    days, axis, states, _, _ = masks(ROOT)
    cuts, _, _ = calendar(days, axis, states)
    daily = market_work(x, direct, days, cuts, axis, states)

    def key(pair):
        i, j = pair
        return axis[j][0], days[cuts[i]]

    source = load(ROOT / TARGET / "income", INCOME)
    verify(source)
    versions = {(c, cut): (n, idx) for n, (c, cut, idx) in enumerate(source["records"])}
    reviews = {row[0]: row[1:] for row in load(ROOT / TARGET / "review", RESULT)["retrospective"]}
    updated = {(r["code"], r["cutoff"]): r["facts"]["finding"] for r in
               load(ROOT / DESTINATION / "reconciliation", AUDIT)["records"]}
    totals = read("income")["supplement"]
    history, leads, chains, earnings = Counter(), Counter(), {}, set()
    for pair in direct | prior | provisional:
        code, cutoff = k = key(pair)
        n, idx = versions[k]
        state = source["states"][idx][1]
        verify_identity(code, cutoff, state)
        require(amount(int(totals[pair])) == state[2]["joined"], "Income state differs")
        parts = state[1]["joined"]
        require(parts and all(p < stamp < cutoff for _, p, stamp, *_ in parts), "Late fiscal evidence")
        chains[k] = [(code, p, stamp, token) for _, p, stamp, token, *_ in parts]
        if pair in direct:
            if n in reviews and not x["fixed"][pair]:
                label, _, level, _ = reviews[n]
                earnings.add(k)
                history[label] += 1
                leads[updated.get(k, level)] += 1
            elif n not in reviews:
                require(state[2]["1"] == state[2]["joined"], "Missing fiscal classification")
    old, audit, cases = ({key(cell) for cell in group} for group in (prior, provisional, direct))
    archive = audit_index()
    known_terms = related_terms(source, reviews, updated)
    documents = document_index()
    require(counts["E"]["direct"] == counts["overlap"], "E exceptions extend beyond A")
    shared = {key(pair) for pair in direct if wide["E"][pair]} & earnings
    checked = summarize(old, chains, archive)
    original = baseline["attribution"]["audit"]
    require((checked["term_uses"], checked["matched_uses_in_old_index"], checked["complete_in_old_index"])
            == (original["terms"], original["dated_terms"], original["all_terms_documented"]),
            "Original sample match rates changed")
    return {
        "plan_sha256": PLAN, "screen_sha256": SCREEN, "original_sample": checked,
        "provisional_sample": summarize(audit, chains, archive),
        "sample_overlap": len(audit & old), "direct_and_sample_overlap": len(cases & audit),
        "earnings_exceptions": summarize(earnings, chains, archive),
        "earnings_by_history": dict(history), "earnings_by_existing_lead": dict(leads),
        "earnings_and_provisional_audit": summarize(earnings | audit, chains, archive),
        "other_index_comparison": {
            "earnings": queue_size(earnings, chains, archive, known_terms),
            "provisional_audit": queue_size(audit, chains, archive, known_terms),
            "combined": queue_size(earnings | audit, chains, archive, known_terms),
        },
        "document_index_control": index_control(source, documents),
        "disclosure_priorities": disclosure_priorities(
            shared, earnings, audit, chains, archive | known_terms, documents),
        "physical_indexes": {
            label: remaining_work(group, chains, archive | known_terms, documents)
            for label, group in (("earnings", earnings), ("provisional_audit", audit),
                                 ("combined", earnings | audit))
        },
        "market_and_activity": daily, "new_documents": 0, "actual_audit": False,
        "admission": False, "returns": False, "holdout": False,
    }


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))
