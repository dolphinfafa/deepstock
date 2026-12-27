"""No duplicate keys, publication leaks, or implicit combination of evidence levels."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_component_terms as terms


def test_key_repetitions_or_missing_are_not_balanced():
    row = dict(issuer="A", cutoff="20121130")
    assert terms.by_key([row], "issuer", 1) == {("A", "20121130"): row}
    with pytest.raises(DataQualityError):
        terms.by_key([row, row], "issuer", 2)
    with pytest.raises(DataQualityError):
        terms.by_key([row], "issuer", 2)


@pytest.mark.parametrize("state", ["open", "original", "individual", "new_conditional", "new_restricted"])
def test_component_and_total_are_separate(state):
    row = dict(pair="x", result="opposite", state="different")
    item = dict(pair="x", result="opposite", state=state, with_before=False)
    assert terms.evidence("difference", row, item, None) == ["different", "opposite", state, False, "x"]
    with pytest.raises(DataQualityError):
        terms.evidence("difference", row, {**item, "result": "same_sign"}, None)
    with pytest.raises(DataQualityError):
        terms.evidence("difference", row, item, item)


def test_linked_comparison_does_not_certify_trailing_terms():
    early = dict(group="opposite", item=list(range(7)), supported=True, explicit=False)
    row = dict(pair=terms.pin(early["item"][:6]), result="same_sign", state="opposite")
    assert terms.evidence("difference", row, None, early)[:3] == ["opposite", "same_sign", "linked"]
    with pytest.raises(DataQualityError):
        terms.evidence("difference", row, None, dict(early, supported=False, explicit=True))
    with pytest.raises(DataQualityError):
        terms.evidence("none", row, None, early)


def test_only_unresolved_ambiguous_terms():
    early = dict(group="ambiguous", item=list(range(7)), supported=False, explicit=False)
    row = dict(pair=terms.pin(early["item"][:6]), result="unresolved", state="ambiguous")
    assert terms.evidence("ambiguous", row, None, early)[2] == "open"
    with pytest.raises(DataQualityError):
        terms.evidence("ambiguous", dict(row, result="opposite"), None, early)


def test_late_annual_is_not_an_available_report():
    key = ("000001.SZ", "20200430")
    row = dict(history="new_gap", exchange_code=key[0], status="same_day", cautions=[])
    missing = dict(reason="annual_unavailable", caution=None, evidence="no_prior_annual")
    assert terms.fiscal(key, row["history"], "", row, missing) == ["same_day", False, "no_prior_annual"]
    for wrong in [dict(row, status="prior_clean"), dict(row, exchange_code="000002.SZ")]:
        with pytest.raises(DataQualityError):
            terms.fiscal(key, row["history"], "", wrong, missing)
    with pytest.raises(DataQualityError):
        terms.fiscal(key, row["history"], "", row, None)


@pytest.mark.parametrize("strong,layer", [(True, "strong"), (False, "label")])
def test_labels_remain_distinct(strong, layer):
    row = dict(history="same_period_addition", exchange_code="000001.SZ", status="two_readers",
               strong_columns=strong, cautions=[])
    assert terms.fiscal(("000001.SZ", "20190830"), row["history"], layer, row, None) == ["two_readers", False, ""]
    with pytest.raises(DataQualityError):
        terms.fiscal(("000001.SZ", "20190830"), row["history"], "manual", row, None)
