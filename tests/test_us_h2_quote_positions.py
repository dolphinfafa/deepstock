"""Recover only complete original words in a single filing. Preserve every competing match."""
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_us_departure_extracts import fingerprint
from scripts.us_h2_quote_positions import indices, lift, literal, locations, normalize, restore

ACC = "0000001111-24-000123"
SAMPLE = "Our chief financial officer resigned from this position."


def question(text=SAMPLE):
    return fingerprint(ACC, "support", normalize(text))


def test_normalization_keeps_unique_offsets_and_native_grammar():
    doc = "First.  " + SAMPLE + " Later."
    evidence, reports = restore(ACC, [question()], ["section"], doc, doc)
    pos = evidence[0]["offsets"][0][1]
    assert doc[slice(*pos)] == SAMPLE[:-1]
    assert reports[0]["literal"]["offices"]["cfo"]["explicit"]
    assert json.loads(json.dumps(evidence)) == evidence


def test_all_same_section_occurrences_are_ambiguous():
    text = SAMPLE + " " + SAMPLE
    local, rows = restore(ACC, [question()], ["section"], text, text)
    assert rows == [dict(location="section", status="multiple", occurrences=2)]
    assert len(local[0]["offsets"]) == 2
    assert locations(ACC, normalize(SAMPLE), [question()]) == [[[0, len(normalize(SAMPLE))]]]
    with pytest.raises(DataQualityError):
        locations(ACC, "none", [question(), question()])


def test_different_body_and_missing_do_not_enter_section():
    query = question("A very long alternative passage with no connection to the earlier statement")
    _, rows = restore(ACC, [question(), query], ["body", "unverified"], "Other", SAMPLE)
    assert rows[0]["location"] == "body" and rows[1]["status"] == "missing"
    with pytest.raises(DataQualityError):
        restore(ACC, [question()], ["section"], "Other", SAMPLE)


def test_non_atomic_characters_and_partial_tokens():
    text = "a\u030a."
    plain, mapping = indices(text)
    assert lift(text, plain, mapping, 0, 1) == ("composition", None)
    text = "\ufb01."
    assert lift(text, *indices(text), 1, 2) == ("expansion", None)
    assert lift(text, *indices(text), 0, 2) == ("unique", [0, 1])
    text = "Mixed"
    assert lift(text, *indices(text), 0, 3) == ("partial", [0, 3])


def test_adjacent_office_or_scope_must_not_create_a_direct_quote():
    text = "Our CEO would resign as Chief Financial Officer"
    a = text.index("resign")
    inside = literal(text, [a, len(text)])
    assert inside["outside_roles"] == ["ceo"] and not inside["offices"]["ceo"]["office"]
    assert inside["prefix"] == ["conditional"]
    another = "Our CEO would. resign as Chief Financial Officer"
    assert not literal(another, [another.index("resign"), len(another)])["prefix"]
