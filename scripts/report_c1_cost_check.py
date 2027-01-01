"""One conditional C1 development recount. Output aggregates only."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from scripts.report_c1_materiality import POLICY, difference, inputs, path, require


PLAN = "197f4fb217a9ef04bb4bb4a92881cfb6b48905e62ac8cf4efb2acb618328d757"
BASELINE = "1d64ebd59627f25975c2be90ce4dd0a7398a1e171d987b248a6d2a9fc838b3a5"
ROLES = ("A", "E")


def pinned(filename, digest):
    raw = Path(filename).read_bytes().replace(b"\r\n", b"\n")
    require(sha256(raw).hexdigest() == digest, "Changed cost check input")
    return raw


def direct_cases(x, alternative):
    """Freeze the issuer-month union once, including market/status-only misses."""
    evidence, market = ~x["fixed"], ~x["strict"]
    masks, counts = {}, {}
    for key in ROLES:
        held = alternative[key]
        require(not np.any(held & ~(x["broad"] & x["good"])), "Invalid alternative")
        masks[key] = held & (evidence | market)
        counts[key] = {
            "previous_definition": int((held & evidence).sum()),
            "also_market_or_status": int((held & evidence & market).sum()),
            "added_market_or_status_only": int((held & market & ~evidence).sum()),
            "unknown_status": int((held & x["status_unknown"]).sum()),
            "direct": int(masks[key].sum()),
        }
    union = masks["A"] | masks["E"]
    counts["overlap"] = int((masks["A"] & masks["E"]).sum())
    counts["issuer_months"] = int(union.sum())
    counts["issuers"] = int(union.any(axis=0).sum())
    counts["months"] = int(union.any(axis=1).sum())
    return union, counts


def count_changes(left, right):
    """Check directional changes against the two-sided difference for equal books."""
    require(left.shape == right.shape and np.array_equal(left.sum(1), right.sum(1)),
            "Book sizes disagree")
    counts = np.count_nonzero(left & ~right, axis=1)
    require(np.array_equal(2 * counts, np.count_nonzero(left ^ right, axis=1)),
            "Inconsistent displacement count")
    return int(counts.sum()), int(counts.max())


def passes(counts, limits):
    total, peak = counts
    return total <= limits[0] and peak <= limits[1]


def random_check(x, strict, cleared, policy):
    """Reuse the exact December issuer draws. Cleared cells agree in every draw."""
    rng = np.random.default_rng(policy["seed"])
    counts = {k: [] for k in ROLES}
    for _ in range(policy["random_arms"]):
        wide = rng.random(x["strict"].shape[1]) < 0.5
        variant = path(x, wide | cleared)
        for k in ROLES:
            counts[k].append(count_changes(strict[k], variant[k]))
    return {
        k: {
            "random_pass": sum(passes(pair, policy["slots"][k]) for pair in values),
            "random_median": float(np.median([v[0] for v in values])),
            "draws": len(values),
        }
        for k, values in counts.items()
    }


def rank_sum(values):
    """Twice the average rank, including ties. Independent of pandas."""
    ordered = np.sort(values)
    return np.searchsorted(ordered, values) + np.searchsorted(ordered, values, side="right") + 1


def replay(x, allow, rule, reference):
    """Independent selection with own history and with reference prior holdings."""
    size, buffer, cap = rule
    use = np.where(allow, x["broad"], x["strict"])
    valid = np.where(allow, x["good"], x["fixed"])
    own, shared = np.zeros_like(use), np.zeros_like(use)
    for i in range(len(use)):
        cutoff = np.quantile(x["floating"][i, use[i]], 0.30)
        eligible = use[i] & valid[i] & (x["floating"][i] > cutoff)
        if cap is not None:
            eligible &= x["close"][i] <= cap
        indices = np.flatnonzero(eligible)
        require(len(indices) >= size, "Too few eligible securities")
        score = rank_sum(x["ep"][i, indices]) + rank_sum(-x["ratio"][i, indices])
        order = indices[np.lexsort((x["names"][i, indices], -score))]
        for output, prior in ((own, own), (shared, reference)):
            retained = set(order[:buffer][prior[i - 1, order[:buffer]]]) if i else set()
            chosen = list(retained)
            for j in order:
                if len(chosen) == size:
                    break
                if j not in retained:
                    chosen.append(j)
            output[i, chosen] = True
    return own, shared


def attribution(x, cleared, rule, book, reference):
    """Partition missing alternative slots by direct, carried and current effects."""
    independent, shared = replay(x, cleared, rule, reference)
    require(np.array_equal(independent, book), "Independent replay differs")
    missing = reference & ~book
    direct = missing & np.logical_not(cleared) & ~(x["strict"] & x["fixed"])
    indirect = missing & ~direct
    return {
        "direct": int(direct.sum()),
        "restored_by_reference_prior": int((indirect & shared).sum()),
        "unresolved_with_reference_prior": int((indirect & ~shared).sum()),
    }


def evaluate(x, policy, old):
    require(x["strict"].shape == (108, 3086), "Wrong development universe")
    require(not np.any((x["strict"] & ~x["broad"]) | (x["fixed"] & ~x["good"])),
            "The alternative omits strict inputs")
    before, wide = path(x, False), path(x, True)
    cleared, scope = direct_cases(x, wide)
    baseline = {}
    for k in ROLES:
        require(difference(before[k], wide[k]) == old[k]["after"], "Baseline targets differ")
        require(scope[k]["previous_definition"] == old[k]["extra_direct_evidence"],
                "Original direct cases differ")
        rule = policy["portfolios"][k]
        require(np.array_equal(replay(x, True, rule, wide[k])[0], wide[k]),
                "Alternative replay differs")
        baseline[k] = attribution(x, False, rule, before[k], wide[k])
        require(baseline[k]["direct"] == scope[k]["direct"], "Unmatched direct cases")
    original_draws = random_check(x, before, False, policy)
    for k in ROLES:
        require(all(v == old[k][field] for field, v in original_draws[k].items()),
                "Baseline issuer draws differ")

    assumed = path(x, cleared)
    draws = random_check(x, assumed, cleared, policy)
    result = {}
    for k in ROLES:
        full = difference(assumed[k], wide[k])
        check = count_changes(assumed[k], wide[k])
        require(check == (full["slots"], full["peak"]), "Failed count check")
        causes = attribution(x, cleared, policy["portfolios"][k], assumed[k], wide[k])
        require(causes["direct"] == 0 and sum(causes.values()) == full["slots"],
                "Incorrect conditional attribution")
        deterministic = passes(check, policy["slots"][k])
        seeded = 100 * draws[k]["random_pass"] >= 95 * policy["random_arms"]
        result[k] = {
            "baseline": old[k]["after"], "baseline_causes": baseline[k],
            "baseline_draws": original_draws[k], "conditional": full,
            "conditional_causes": causes, "conditional_draws": draws[k],
            "total_and_peak_limits": policy["slots"][k],
            "full_pass": deterministic, "random_pass": seeded, "passes": deterministic and seeded,
        }
    proceed = all(row["passes"] for row in result.values())
    return {
        "plan_sha256": PLAN, "policy_sha256": POLICY, "baseline_sha256": BASELINE,
        "development_months": 108, "direct_scope": scope, "books": result,
        "cost_screen_pass": proceed, "document_days_available": 2 if proceed else 0,
        "decision": "assess document workload" if proceed else "no active idea",
        "real_repairs": 0, "data_admission": False, "returns": False, "holdout": False,
    }


def main():
    pinned("docs/research/c1-cost-check-plan-20270101.md", PLAN)
    prior = json.loads(pinned("docs/research/c1-h7-counts-20261228.json", BASELINE))
    policy = json.loads(pinned("config/cn_monthly_c1_v2.json", POLICY))
    print(json.dumps(evaluate(inputs(), policy, prior["c1"]), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
