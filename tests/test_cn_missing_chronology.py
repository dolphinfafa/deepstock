"""The earlier missing-input view must be independent of subsequent reports and checks."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_missing_chronology as study


def example():
    facts = {"current": dict(publication="20110930", citations=["one"], unreferenced=[],
                             comparative=False, state="sole")}
    case = dict(code="601558.SH", cutoff="20120131", reference="a", original="prior_caution", roles=facts)
    facts["interim"] = dict(facts["current"], comparative=True, originals=[])
    old = [dict(issuer="600000.SH", cutoff="20200430", known="b", annual_absent=True)]
    available = dict(directory="20200430", reported="20200430", next_public="20200529", next_provider="20200529")
    dates = dict(records=old, previous=study.pin(old), later_audit={"600000.SH": available})
    following = dict(code="600000.SH", day="20200430", cutoff="20200529", supported=True, sole=True, issues=[], exact=True)
    return dict(records=[case]), dates, dict(records=[following])


def test_calendar_default_omits_the_future_and_amounts():
    groups = example()
    packet = study.calendar(*groups)
    result = study.describe(packet)
    assert result["cautions"] == 1 and result["documentary"]["prior_comparison_only"] == 1
    assert result["timing"]["same_day"] == 1
    key = "600000.SH", "20200430"
    early = study.describe(packet, *key)
    assert early == dict(record=dict(code=key[0], cutoff=key[1], source="b", reason="annual_unavailable",
                                     evidence="no_prior_annual", caution=None))
    assert study.describe(packet, *key, following=True)["outside_cutoff"]["following"] == "20200529"
    adjusted = deepcopy(groups)
    adjusted[2]["records"][0].update(sole=False, supported=False, issues=["quarter_warning"])
    adjusted[1]["later_audit"][key[0]].update(directory="20200504")
    other = study.calendar(*adjusted)
    assert other["records"] == packet["records"] and other["later_audit"] != packet["later_audit"]
    for code, day, future in [(None, None, True), ("600000.SH", None, False), ("600000.SH", "20200529", False),
                              ("601558.SH", "20120131", True)]:
        with pytest.raises(DataQualityError):
            study.describe(packet, code, day, future)


def test_changed_input_order_inconsistent_source_or_premature_availability_fails():
    papers, days, following = example()
    days["later_audit"]["600000.SH"]["directory"] = "20200429"
    with pytest.raises(DataQualityError):
        study.calendar(papers, days, following)
    papers, days, following = example()
    papers["records"][0]["roles"]["interim"]["originals"] = ["unexpected"]
    with pytest.raises(DataQualityError):
        study.calendar(papers, days, following)
    papers, days, following = example()
    papers["records"].append(papers["records"][0])
    with pytest.raises(DataQualityError):
        study.calendar(papers, days, following)
    papers, days, following = example()
    days["records"][0].update(known="different")
    with pytest.raises(DataQualityError):
        study.calendar(papers, days, following)


def test_documentary_evidence_separates_correction_and_newly_found_original():
    papers, _, _ = example()
    case = papers["records"][0]
    case.update(original="former_comparative", code="601268.SH")
    case["roles"]["interim"]["originals"] = ["separate"]
    assert study.documentary_status(case) == "earlier_original_verified"
    case.update(original="prior_caution", code="001872.SZ")
    del case["roles"]["interim"]
    assert study.documentary_status(case) == "different_comparative"
    case.update(code="002052.SZ")
    case["roles"]["current"].update(state="cancelled")
    assert study.documentary_status(case) == "cancellation_warning"
    case["roles"]["current"].update(publication=case["cutoff"])
    with pytest.raises(DataQualityError):
        study.documentary_status(case)
