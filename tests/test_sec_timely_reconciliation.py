"""Keep current and earlier statements, releases, and actual receipts separate on the fixed SEC denominator."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError

from scripts import report_sec_timely_reconciliation as audit


def example(i=95):
    row = dict(i=i, reason="original_absent", cik=1, form="10-Q", accession="old", single=True, label=True,
               minute=True, possible=True, window=[30, 30], tier=None, additional=None, joint=None,
               alternative_joint=None, notices=[], session="2024-04-25")
    layout = dict(i=i, cik=1, form="10-Q", accession="old", status="paired", visible=True)
    page = dict(i=i, cik=1, form="10-Q", clocks=dict(session=row["session"], joint=row["window"]),
                later="matched", earlier="verified", file=True, evidence=dict(complete=True),
                notice=dict(amended=[], notice=0, results_amendment=0),
                signed=True, accounting=True, additional=True, both=True, joint=row["window"])
    return row, layout, page


def test_timed_supplement_requires_existing_veto_and_disjoint_source():
    row, layout, page = example()
    assert audit.disposition(row, layout, page, None) == "additional_comparison"
    for bad in (dict(reason="late"), dict(cik=2), dict(accession="different"), dict(single=False),
                dict(tier="original"), dict(joint=[10, 10]), dict(notices=["amendment"]), dict(window=[1, 1]),
                dict(alternative_joint=[20, 20]), dict(minute=False)):
        with pytest.raises(DataQualityError):
            audit.disposition(dict(row, **bad), layout, page, None)


@pytest.mark.parametrize("field", ["earlier", "later", "file", "evidence", "notice", "signed"])
def test_published_minute_cannot_override_a_failed_periodic_or_page_check(field):
    row, layout, page = example()
    failures = dict(earlier="statement", later="different", file=False, evidence={"complete": False},
                    notice=dict(amended=[], notice=1, results_amendment=0), signed=False)
    page[field] = failures[field]
    with pytest.raises(DataQualityError):
        audit.disposition(row, layout, page, None)


@pytest.mark.parametrize("i,code", [(11, "unequal_duration"), (111, "heading"), (165, "prior_adjustment")])
def test_all_three_signed_vetoes_require_independent_evidence(i, code):
    row, layout, page = example(i)
    page.update(accounting=False, additional=False, both=False, joint=None, earlier="statement")
    proof = dict(i=i, veto=audit.pin(page))
    assert audit.disposition(row, layout, page, proof) == code
    with pytest.raises(DataQualityError):
        audit.disposition(row, layout, page, dict(proof, veto="other"))


def test_hidden_or_split_sign_stays_excluded():
    row, layout, page = example(8)
    assert audit.disposition(row, dict(layout, status="hidden"), None, None) == "layout_hidden"
    row, layout, page = example(54)
    page.update(reading="split_sign", signed=False, both=False, joint=None)
    assert audit.disposition(row, layout, page, None) == "release_split_sign"


@pytest.mark.parametrize("sec,period,release,label", [
    (100, 120, [110, 170], "sec"), (110, 90, [110, 170], "periodic"), (80, 80, [100, 160], "joint_fixed"),
    (300, 290, [100, 160], "distribution"), (150, 170, [100, 160], "overlap"),
])
def test_independent_latest_input_and_release_interval(sec, period, release, label):
    joint, reason = audit.restrictive([sec]*2, [period]*2, release)
    assert joint == [min(sec, period, x) for x in release] and reason == label


@pytest.mark.parametrize("sec,period,release", [([1, 2], [3, 3], [1, 61]), ([2, 2], [3, 3], [1, 60]),
                                              ([2, 2], [True, True], [1, 61]), ([2.0, 2.0], [3, 3], [1, 61])])
def test_wrong_precision_cannot_change_clocks(sec, period, release):
    with pytest.raises(DataQualityError):
        audit.restrictive(sec, period, release)


def test_supplemental_exhibit_must_use_its_own_recorded_version():
    record = {k: [[k, "2026-12-25T00:00:00+00:00", "later"]] for k in audit.NATIVE}
    record["cutoff"] = "2024-04-25T13:00:00+00:00"
    assert audit.observed(record, "additional")["attachment"] == "additional"
    assert audit.observed(record, "chosen")["attachment"] == "chosen"
    for kind in ("duplicate", "earlier", "missing", "equal"):
        v = deepcopy(record)
        if kind == "duplicate":
            v["additional"] = v["chosen"]
        if kind == "earlier":
            v["current"][0][1] = "2024-04-25T12:59:59+00:00"
        if kind == "equal":
            v["prior"][0][1] = record["cutoff"]
        if kind == "missing":
            v["primary"] = []
        with pytest.raises(DataQualityError):
            audit.observed(v, "chosen")


def test_multiple_tables_cannot_disguise_distinct_exhibit_versions():
    def cells(version):
        def on(end):
            return [dict(end=end, form="10-Q", version=version, kind=k, amount="x") for k in ("basic", "diluted")]
        return dict(main=on("2024-03-31"), prior=on("2023-03-31"))
    repeated = [dict(forms={"10-Q": dict(checks=[cells("first"), cells("first")])})]
    row = dict(i=0, form="10-Q", additional="repeated_tables")
    assert audit.exhibition(row, "repeat", [], [], repeated, {}) == ["first", "2024-03-31", "2023-03-31"]
    repeated[0]["forms"]["10-Q"]["checks"][1] = cells("second")
    with pytest.raises(DataQualityError):
        audit.exhibition(row, "repeat", [], [], repeated, {})
