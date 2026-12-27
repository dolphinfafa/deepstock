"""A modifier in the direct grammar is distinct from one outside it."""
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts.us_h2_quote_owner import classify, expressions, question, stats


def read(text, quote=None):
    a = text.index(quote) if quote else 0
    b = a+len(quote) if quote else len(text)
    data = classify(text, expressions(text), a, b)
    hit, = data["cfo"]
    return hit


@pytest.mark.parametrize("term,group", [("the Company's ", "company"), ("Registrant\u2019s ", "registrant"),
                                        ("our ", "first_person"), ("its ", "third_person"), ("her ", "personal"),
                                        ("the ", "article"), ("", "unqualified")])
def test_ownership_in_departure_phrase(term, group):
    item = read("Pat Reed will resign as " + term + "interim CFO.")
    assert item["modifier"] == group and item["syntax"] == "future" and item["original"]
    assert "Reed" not in json.dumps(item)


def test_context_does_not_supply_employer():
    v = read("Our CFO resigned, effective March 31, 2024.", "CFO resigned")
    assert v["outside"] == ["first_person"] and not v["flags"]["effective"]
    assert v["modifier"] == "unqualified" and v["title_first"]
    assert v["changed"] == ["effective", "effective_date"]


def test_qualifier_beginning_outside_quote_must_stay_out():
    v = read("The company will not accept his resignation as CFO of the subsidiary.", "resignation as CFO")
    assert v["group_outside"] and v["syntax"] == "noun"
    assert "negation" in v["changed"] and not v["flags"]["negation"]
    assert not v["following"] and v["modifier"] == "unqualified"


def test_adjacent_company_phrase_and_date():
    v = read("She has resigned as CFO of the Company, effective on April 1, 2024.")
    assert v["modifier"] == "unqualified" and v["following"] == "company"
    assert v["syntax"] == "past_or_perfect" and v["flags"]["effective_date"]
    assert stats([v])["following_company"] == 1


def test_intent_and_conditional_are_wording_only():
    v = read("She may intend to resign as the CFO for an affiliate.")
    assert v["syntax"] == "infinitive" and v["following"] == "affiliate"
    assert v["flags"]["intent"] and v["flags"]["contingency"] and v["flags"]["group"]


def test_unlocated_and_clipped():
    missing = dict(location="unverified", status="missing")
    assert question(dict(location="unverified", offsets=[]), missing, "", []) == missing
    text = "She had resigned as CFO."
    assert not read(text, "resigned as CFO")["original"]
    with pytest.raises(DataQualityError):
        classify(text, expressions(text), -1, len(text))


def test_role_with_a_successor_and_two_expressions():
    text = "He resigned as CEO. She will resign as CFO, and her successor was named."
    data = classify(text, expressions(text))
    assert not data["ceo"][0]["flags"]["successor"]
    assert data["cfo"][0]["flags"]["successor"]
