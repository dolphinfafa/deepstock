"""The 40 potential filing clocks cannot be counted as 40 fully supported observations."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_joint_gaps as audit


def entry(**values):
    row = dict(i=65, cik=50863, form="10-Q", single=True, label=True, original="absent", earlier=None,
               minute=True, tier=None, signed=False, signed_page=False, joint=None, original_joint=None, window=[7, 7],
               possible=True, durations=0, covered=False, notices=[], diagnostics=[], additional=None,
               alternative_joint=None, accounting={k: ["unique"] * 3 for k in audit.KINDS})
    return dict(row, **values)


@pytest.mark.parametrize("changed,label", [
    ({"form": "", "possible": False}, "unmapped"), ({"possible": False}, "late"),
    ({"single": False, "minute": False}, "multiple_registrants"), ({"minute": False}, "missing_minute"),
    ({"tier": "markup", "signed": True}, "separate_page"), ({"tier": "spacing"}, "incomplete_sign"),
    ({"tier": "original", "joint": [5, 5]}, "complete"), ({"earlier": "duration"}, "earlier_duration"),
    ({"earlier": "amended"}, "earlier_amended"), ({"original": "conflict"}, "original_conflict"),
    ({"accounting": {"basic": ["unique", "missing", "unique"]}}, "missing_signed_facts"),
    ({"original": "repeated"}, "original_repeated"), ({"original": "incomplete"}, "original_incomplete"),
    ({}, "original_absent"),
])
def test_mutually_exclusive_explanations(changed, label):
    assert audit.reason(entry(**changed)) == label


def extra(**items):
    return dict(dict(i=65, cik=50863, form="10-Q", accounting=True, earlier="verified", signed=True,
                     overlap=False, clocks={"joint": [7, 7]}, joint=[7, 7]), **items)


def test_readable_different_duration_is_not_previous_accounting_coverage():
    row = entry(durations=1, form="10-K", window=None, possible=False)
    audit.additional(row, "spacing", extra(overlap=True, form="10-K", clocks={"joint": None}, joint=None))
    assert row["tier"] == "spacing" and row["signed_page"] and not row["covered"]
    assert not row["joint"] and audit.reason(row) == "late"


@pytest.mark.parametrize("change", [
    dict(cik=4), dict(i=77), dict(form="10-K"), dict(signed=False), dict(earlier="amended"),
    dict(overlap=True), dict(joint=None), dict(clocks={"joint": [8, 8]}),
])
def test_reject_changed_primary_timing_sign_and_form(change):
    with pytest.raises(DataQualityError):
        audit.additional(entry(), "spacing", extra(**change))


def test_same_duration_cannot_be_counted_twice():
    row = entry()
    audit.additional(row, "spacing", extra())
    assert row["signed_page"] and row["joint"] == [7, 7]
    with pytest.raises(DataQualityError):
        audit.additional(row, "spacing", extra())


def test_date_only_signed_release_does_not_have_a_joint_minute():
    row = entry(original="reader")
    item = dict(i=65, cik=50863, form="10-Q", verified=True, earlier="verified", signed=True,
                matching_timed_page=False, notice_joint=[7, 7], table_joint=None)
    audit.additional(row, "markup", item)
    assert audit.reason(row) == "separate_page" and not row["signed_page"]
    invalid = dict(item, table_joint=[7, 7])
    with pytest.raises(DataQualityError):
        audit.additional(entry(), "markup", invalid)


def test_alternative_checks_are_separate_and_do_not_change_the_denominator():
    rows = [entry(i=i, window=None, possible=False) for i in range(200)]
    rows[81] = entry(i=81, tier="spacing")
    rows[124] = entry(i=124, original="repeated")
    rows[149] = entry(i=149, earlier="statement", possible=False, window=None)
    readings = [dict(i=81, signed=True, timed=False, joint=None, original_excluded=True),
                dict(i=124, signed=True, timed=True, joint=[7, 7], original_excluded=True)]
    alternative = dict(i=149, cik=50863, retained_veto=True, calendar={"timely": False})
    audit.annotate(rows, readings, alternative)
    assert rows[81]["reason"] == "incomplete_sign" and not rows[81]["alternative_joint"]
    assert rows[124]["reason"] == "original_repeated" and rows[124]["extended"] == "repeated_tables"
    assert rows[149]["reason"] == "late" and not rows[149]["alternative_joint"]
    result = audit.describe(rows)
    assert result["all"] == {"events": 200, "issuers": 1}
    assert result["joint"]["events"] == 0 and result["alternative"]["events"] == 1
    assert sum(result["reasons"].values()) == 200 and len(result["margins"]) == 1
    for key in ("timed", "joint"):
        wrong = deepcopy(readings)
        wrong[0][key] = True
        with pytest.raises(DataQualityError):
            audit.annotate(deepcopy(rows), wrong, alternative)


def test_duplicated_notice_checks_preserve_each_distinct_role():
    event = dict(record={"accession": "a"}, timing="prior_eligible")
    search = dict(role="prior", amendments=[event])
    notes = dict(searches=[search, search], same_day_item=[event], non_reliance=[])
    assert audit.changes(notes) == [["prior", "a", "prior_eligible"], ["same_day_item", "a", "prior_eligible"]]
