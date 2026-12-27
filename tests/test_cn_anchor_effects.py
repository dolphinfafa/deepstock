"""Retain field, publication and disclosure constraints after a positive identity comparison."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_anchor_effects import comparison, metrics


def test_repaired_identity_does_not_resolve_a_conflict_or_missing_evidence():
    old = dict(finding="primary_amounts", numerical=True, dispute=True)
    result = dict(resolved=dict(combined=True), fields=False, single=True)
    facts = comparison(old, result)
    assert facts["linked"] and facts["numerical"] and not facts["sole"] and not facts["checked"]
    with pytest.raises(DataQualityError):
        comparison(old, dict(result, fields=True))
    with pytest.raises(DataQualityError):
        comparison(dict(old, numerical=False), result)


def test_recompute_the_chain_including_downgrades():
    base = dict(finding="primary_amounts", numerical=True, dispute=False, linked=True, sole=True)
    for linked in (False, True):
        for fields in (False, True):
            for single in (False, True):
                result = dict(resolved=dict(combined=linked), fields=fields, single=single)
                facts = comparison(base, result)
                assert facts["linked"] == linked
                assert facts["checked"] == (linked and fields)
                assert facts["sole"] == (linked and fields and single)


def test_disjoint_transitions_and_open_dates():
    records = [dict(code=str(j), cutoff="20140131", prior=a, now=b, outside=False,
                    reasons=["missing"] if not b else [], checked=b, sole=False)
               for j, (a, b) in enumerate([(False, True), (False, False), (True, True), (True, False)])]
    status = metrics(records)
    assert status["transitions"] == {"retained": 1, "withdrawn": 1, "still_open": 1, "newly_linked": 1}
    assert status["unresolved"] == 2 and status["cutoffs"] == 1 and status["sole"] == 0
