import pytest

from deepstock.data.store import DataQualityError
from scripts.report_sec_periodic_linked_pairs import (
    check_pair, counts, original_dates, pin, without_bounds,
)


def test_unverified_projection_is_kept_as_a_diagnostic():
    section = dict(status="unbounded", words=None)
    original = dict(status="unbounded", targets=[117283])
    shifted = dict(status="unbounded", targets=[117298])
    result = without_bounds(section, original, shifted)
    assert result["revised"] == original and result["ignored"] == shifted
    assert result["fragment"] == pin(section) and not result["gain"]
    assert without_bounds(section, original, original)["ignored"] is None
    original_dates(dict(form="10-Q"), result, dict(risk=section), dict(risk=original))
    assert result["revised"]["targets"] == [117283]


@pytest.mark.parametrize("words,old,new", [
    (0, "unbounded", "unbounded"), (5, "unbounded", "unbounded"), (None, "both", "unbounded"),
    (None, "unbounded", "both"), (None, "unbounded", "start_only"),
])
def test_unverified_case_cannot_authorize_a_section(words, old, new):
    with pytest.raises(DataQualityError):
        without_bounds(dict(words=words), dict(status=old), dict(status=new))


@pytest.mark.parametrize("form,state", [("10-Q", "both"), ("10-K", "unresolved_link"), ("10-K", "both")])
def test_do_not_replace_previous_or_annual_link(form, state):
    section = dict(status="long", words=505)
    old = dict(status=state, targets=[1])
    result = dict(status="long", original=old, revised=dict(old, targets=[2]), fragment=pin(section))
    with pytest.raises(DataQualityError):
        original_dates(dict(form=form), result, dict(risk=section), dict(risk=old))


def sample():
    a = dict(form="10-Q", cik=45, accession="new", filed="2024-04-10", url="local-current")
    b = dict(a, accession="earlier", filed="2023-04-15", url="local-earlier")
    pair = dict(keys=[pin(a), pin(b)], cik=45, first=4, form="10-Q", mapping="unique", result="collect")
    earlier = dict(group="missing", keys=pair["keys"], first=4, cik=45, observed=[], comparison=None)
    return pair, a, b, earlier


@pytest.mark.parametrize("change", [
    dict(cik=46), dict(group="linked"), dict(first=5), dict(comparison={"both": False}),
    dict(observed=["held"]), dict(keys=["current", "earlier"]),
])
def test_retain_original_membership_and_previous_absence(change):
    pair, a, b, prior = sample()
    check_pair(pair, a, b, prior)
    with pytest.raises(DataQualityError):
        check_pair(pair, a, b, {**prior, **change})
    with pytest.raises(DataQualityError):
        check_pair(pair, b, a, prior)
    with pytest.raises(DataQualityError):
        check_pair(dict(pair, mapping="multi_class"), a, b, prior)


def test_distinct_issuers_by_form():
    evidence = dict(details=dict(status="matched"), same=True, mdna=True)
    update = dict(risk=True, both=True)
    report = dict(before=evidence, old=dict(risk=False, both=False), new=update)
    pair = dict(cik=5, baseline=evidence, comparison=report, amendments=[], form="10-Q",
                documents=[dict(changed=False, reading=dict(gain=False))])
    result = counts(dict(records=[pair, pair, dict(pair, form="10-K")]))
    assert result["10-Q"]["pairs"] == 2 and result["10-Q"]["joint_issuers"] == 1
    assert result["10-K"]["issuers"] == 1 and result["10-K"]["old_both"] == 0
