"""Synthetic checks for the fixed C1 document cost decision."""
import json

import numpy as np
import pytest

from scripts.report_c1_cost_check import (
    BASELINE, PLAN, POLICY, attribution, count_changes, direct_cases, passes, pinned,
    random_check, rank_sum, replay,
)
from scripts.report_c1_materiality import path


def sample(rows=2, width=7):
    sequence = np.tile(np.arange(width, dtype=float), (rows, 1))
    ok = np.ones(sequence.shape, dtype=bool)
    return dict(strict=ok.copy(), fixed=ok.copy(), broad=ok.copy(), good=ok.copy(),
                status_unknown=~ok, ep=sequence, ratio=np.ones_like(sequence),
                floating=sequence + 1, close=np.full_like(sequence, 15),
                names=sequence.astype(str))


def test_policy_and_predeclared_files(tmp_path):
    pinned("docs/research/c1-cost-check-plan-20270101.md", PLAN)
    pinned("docs/research/c1-h7-counts-20261228.json", BASELINE)
    policy = json.loads(pinned("config/cn_monthly_c1_v2.json", POLICY))
    assert policy["slots"] == {"A": [108, 5], "E": [21, 2]}
    assert policy["random_arms"] == 256 and policy["seed"] == 20261228
    changed = tmp_path / "modified"
    changed.write_text("modified")
    with pytest.raises(ValueError, match="Changed cost check input"):
        pinned(changed, PLAN)


def test_only_selected_issuer_months_market_status_both_and_overlap():
    x = sample()
    x["fixed"][0, [0, 2, 6]] = False
    x["strict"][0, [1, 2, 3]] = False
    x["status_unknown"][0, 3] = True
    x["fixed"][1, 0] = False
    books = {k: np.zeros_like(x["strict"]) for k in ("A", "E")}
    books["A"][0, :3] = True
    books["E"][0, 2:4] = True
    union, scope = direct_cases(x, books)
    assert scope["A"] == dict(previous_definition=2, also_market_or_status=1,
                              added_market_or_status_only=1, unknown_status=0, direct=3)
    assert scope["E"]["unknown_status"] == scope["E"]["added_market_or_status_only"] == 1
    assert scope["overlap"] == 1 and scope["issuer_months"] == scope["issuers"] == 4
    assert scope["months"] == 1 and union[0, :4].all() and union.sum() == 4
    assert not union[1, 0] and not union[0, 6]
    x["good"][0, 2] = False
    with pytest.raises(ValueError, match="Invalid alternative"):
        direct_cases(x, books)


def test_reference_prior_distinguishes_one_direct_and_one_carried_change():
    x = sample()
    x["strict"][0, -1] = False
    rule = (1, 2, None)
    reference = np.zeros_like(x["strict"])
    reference[:, -1] = True
    strict, shared = replay(x, False, rule, reference)
    assert strict[:, -2].all() and shared[1, -1]
    assert count_changes(strict, reference) == (2, 1)
    assert attribution(x, False, rule, strict, reference) == dict(
        direct=1, restored_by_reference_prior=1, unresolved_with_reference_prior=0)
    assumed, _ = replay(x, ~x["strict"], rule, reference)
    assert count_changes(assumed, reference) == (0, 0)
    assert not x["strict"][0, -1]
    with pytest.raises(ValueError, match="Book sizes"):
        count_changes(strict, np.zeros_like(strict))


def test_independent_replay_matches_legacy_with_caps_ties_and_retention():
    x = sample(6, 240)
    rng = np.random.default_rng(7)
    for key in ("ep", "ratio"):
        x[key] = rng.integers(1, 13, size=x[key].shape).astype(float)
    x["close"][:, 40:60] = 25.01
    x["close"][:, 60:70] = 25
    x["fixed"][:, 150:167] = False
    x["strict"][2:4, 200:215] = False
    wide = path(x, True)
    union, _ = direct_cases(x, wide)
    for allow in (False, True, union, union | (rng.random(240) < 0.5)):
        books = path(x, allow)
        for k, rule in (("A", (100, 200, None)), ("E", (20, 40, 25))):
            independent, _ = replay(x, allow, rule, wide[k])
            np.testing.assert_array_equal(independent, books[k])
    np.testing.assert_array_equal(rank_sum(np.array([17., 7., 7., 5.])), [8, 5, 5, 2])
    assert passes((108, 5), (108, 5)) and passes((21, 2), (21, 2))
    assert not passes((21, 3), (21, 2)) and not passes((109, 5), (108, 5))


def test_issuer_draws_keep_cleared_cells_consistent():
    x = sample(3, 200)
    x["fixed"][:, -1] = False
    policy = dict(random_arms=12, seed=4, slots={"A": (0, 0), "E": (0, 0)})
    base = random_check(x, path(x, False), False, policy)
    expected = sum(np.random.default_rng(4).random((12, 200))[:, -1] >= 0.5)
    assert 0 < expected < 12
    assert all(row["random_pass"] == expected for row in base.values())
    rows = random_check(x, path(x, True), ~x["fixed"], policy)
    assert all(row["random_pass"] == 12 and row["random_median"] == 0 for row in rows.values())
