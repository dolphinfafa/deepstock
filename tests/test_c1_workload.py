"""Check dated evidence workload, draw timing and conditional cost gates."""
import json

import numpy as np
import pytest

from scripts.report_c1_workload import (
    PLAN, SCREEN, disclosure_priorities, index_control, paper_key, pinned, queue_size,
    remaining_work, sample, summarize,
)


def test_cost_screen_control():
    pinned("docs/research/c1-workload-plan-20270101.md", PLAN)
    counts = json.loads(pinned("docs/research/c1-cost-counts-20270101.json", SCREEN))
    scope = counts["direct_scope"]
    assert scope["issuer_months"] == sum(scope[k]["direct"] for k in "AE") - scope["overlap"]
    for k in "AE":
        row = counts["books"][k]
        assert scope[k]["direct"] == scope[k]["previous_definition"] + scope[k]["added_market_or_status_only"]
        for stage in ("baseline", "conditional"):
            assert row[stage]["slots"] == sum(row[stage + "_causes"].values())
        assert row["conditional"]["slots"] <= row["total_and_peak_limits"][0]
        assert row["conditional"]["peak"] <= row["total_and_peak_limits"][1]
        assert row["conditional_draws"]["random_pass"] >= 244
    assert counts["cost_screen_pass"] and counts["document_days_available"] == 2
    assert not any(counts[k] for k in ("real_repairs", "data_admission", "returns", "holdout"))


def test_published_workload_reconciles_to_each_source_and_priority():
    data = json.loads(pinned("docs/research/c1-workload-counts-20270101.json",
                             "414468bbc2ca8ae5a2a50ef1a3f381d8f75dc607d348a4fdb6e78a947010573e"))
    assert data["plan_sha256"] == PLAN and data["screen_sha256"] == SCREEN
    assert not any(data[k] for k in ("new_documents", "actual_audit", "admission", "returns", "holdout"))
    assert data["original_sample"]["matched_uses_in_old_index"] == 1
    for name, table in (("combined", "earnings_and_provisional_audit"), ("earnings", "earnings_exceptions"),
                        ("provisional_audit", "provisional_sample")):
        first = data[table]["unmatched_unique_in_old_index"]
        reviews = data["other_index_comparison"][name]
        physical = data["physical_indexes"][name]
        assert first - reviews["extra_keys_with_leads"] == reviews["outside_both_indexes"]
        assert reviews["outside_both_indexes"] - physical["extra_amount_leads"] == physical["without_amount_lead"]
        assert (physical["without_document_lead"] + physical["same_issuer_period_and_date_without_amount_match"]
                == physical["without_amount_lead"])
    priorities = data["disclosure_priorities"].values()
    assert sum(p["terms"] for p in priorities) == data["earnings_and_provisional_audit"]["unique_terms"]
    assert sum(p["uses"] for p in priorities) == data["earnings_and_provisional_audit"]["term_uses"]
    for field in ("without_document", "without_amount"):
        assert sum(p[field] for p in priorities) == data["physical_indexes"]["combined"][field + "_lead"]
    assert all(sum(p["outstanding_by_period_end"].values()) == p["without_amount"] for p in priorities)


def test_draw_reuses_seed_but_tracks_post_change_holdings():
    book = np.ones((108, 21), dtype=bool)
    book[:, -1] = False
    rows, digest = sample(book, 20261229)
    assert len(rows) == 100 and (rows, digest) == sample(book, 20261229)
    book[:, 0], book[:, -1] = False, True
    shifted, new_digest = sample(book, 20261229)
    assert digest != new_digest and shifted == {(i, j+1) for i, j in rows}
    with pytest.raises(ValueError, match="Wrong E book"):
        sample(book[1:], 20261229)


def test_repeated_terms_leave_publication_and_amount_versions_distinct():
    code = "000001.SZ"
    original = (code, "20171231", "20180401", "a")
    later = (code, "20171231", "20180420", "a")
    different = (code, "20171231", "20180420", "b")
    chains = {(code, "20180531"): [original], (code, "20180629"): [original, later, different]}
    assert summarize(chains, chains, {original}) == dict(
        issuer_months=2, issuers=1, term_uses=4, unique_terms=3, issuer_publication_days=2,
        matched_uses_in_old_index=2, unmatched_unique_in_old_index=2, complete_in_old_index=1)
    assert queue_size(chains, chains, {original}, {original, later}) == dict(
        extra_keys_with_leads=1, outside_both_indexes=1, issuer_days_outside_both=1,
        issuers_outside_both=1, chains_with_all_keys_indexed=1)
    assert remaining_work(chains, chains, set(), {("000001", "20171231", "20180420"): {"a"}}) == dict(
        extra_amount_leads=1, same_issuer_period_and_date_without_amount_match=1,
        without_document_lead=1, without_amount_lead=2, distinct_issuer_days_without_amount_lead=2)


def test_papers_use_the_historic_identifier_at_publication():
    before = ("001872.SZ", "20180930", "20181225", "a")
    after = ("001872.SZ", "20180930", "20181226", "a")
    assert paper_key(before) == ("000022", "20180930", "20181225")
    assert paper_key(after) == ("001872", "20180930", "20181226")
    wrong = {("001872", "20180930", "20181225"): {"a"}, ("001872", "20180630", "20181226"): {"a"}}
    source = {"states": [[0, [before[0], {"joined": [[0, *before[1:]], [0, *after[1:]]]}]]]}
    with pytest.raises(ValueError, match="indexes do not match"):
        index_control(source, wrong)
    assert index_control(source, {**wrong, paper_key(before): {"a"}}) == dict(
        document_keys=3, development_keys=2, dated_matches=1, amount_matches=1)
    with pytest.raises(ValueError, match="master identifier"):
        paper_key(("000022.SZ", *after[1:]))


def test_disclosure_priority_preserves_reuse_across_books_and_audit():
    first = ("000001.SZ", "20171231", "20180420", "a")
    other = ("000001.SZ", "20180331", "20180424", "b")
    third = ("000001.SZ", "20180630", "20180823", "c")
    chains = {1: [first], 2: [first, other], 3: [first, third]}
    groups = disclosure_priorities({1}, {1, 2}, {2, 3}, chains, {other}, {paper_key(third): {None}})
    assert groups["both_books"] == dict(terms=1, uses=3, reused_terms=1, without_amount=1,
                                       without_document=1, outstanding_by_period_end={"1231": 1})
    assert groups["remaining_A"]["without_amount"] == 0
    assert groups["provisional_audit_only"]["outstanding_by_period_end"] == {"0630": 1}
    assert groups["provisional_audit_only"]["without_document"] == 0
