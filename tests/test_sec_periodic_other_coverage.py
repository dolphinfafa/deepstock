import pytest

from deepstock.data.store import DataQualityError

from scripts import report_sec_periodic_other_coverage as review


def section(status="long", words=230):
    return dict(status=status, headings=1, candidates=int(words is not None), words=words, unbounded=0)


@pytest.mark.parametrize("role", ["no_caption", "end_disagreement", "imprecise_target", "both", "start_only"])
def test_length_and_independent_navigation_remain_separate(role):
    result = review.assess_section(section(), dict(status=role))
    assert result["words"] == 230 and result["state"] == "long" and result["linked"] == role


def test_preserve_unchanged_but_qualified_and_reference():
    parsed = dict(section("unchanged_wording", 35), qualified=True, reference=True, unchanged=True)
    i = review.assess_section(parsed, dict(status="both", caption_links=1))
    assert i["changed_qualifier"] and i["reference"] and i["unchanged"]


@pytest.mark.parametrize("text,head,words", [
    ("Item 1A. Risk Factors", 1, 1), ("Risk factors are discussed above", 0, 1),
    ("See item 1 a: risk factors", 1, 1), ("No such headings", 0, 0),
])
def test_raw_phrase_is_only_a_lead(text, head, words):
    parsed = dict(risk=section("short", 17), mdna=section())
    nav = dict(risk=dict(status="no_caption"), mdna=dict(status="both"), same_projection=True)
    result = review.explain(dict(text=text), parsed, nav)
    assert result["explicit_risk"] == head and result["risk_words"] == words
    assert result["risk"]["linked"] == "no_caption"


def test_no_fiscal_template_transfer_to_a_different_issuer():
    with pytest.raises(DataQualityError):
        review.fiscal_evidence({"cik": 1}, "", {}, {"status": "common"})


def test_do_not_reuse_partial_fiscal_totals():
    with pytest.raises(DataQualityError):
        review.wrap([], review.BASELINE)
