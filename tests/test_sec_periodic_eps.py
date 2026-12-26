"""Synthetic filing contexts for the original EPS reader. No SEC network access."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_periodic_eps as eps


def fixture(inner, more=""):
    return f"""<html xmlns:ix="{eps.IX[1:-1]}" xmlns:x="{eps.XB[1:-1]}"
    xmlns:g="http://fasb.org/us-gaap/2024" xmlns:c="{eps.USD[0]}"
    xmlns:t="{eps.REGISTRY}2020-02-12" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <x:context id="C"><x:entity><x:identifier scheme="{eps.SCHEME}">0000001234</x:identifier>{more}</x:entity>
    <x:period><x:startDate>2024-01-01</x:startDate><x:endDate>2024-03-31</x:endDate></x:period></x:context>
    <x:unit id="U"><x:divide>
    <x:unitNumerator><x:measure>c:USD</x:measure></x:unitNumerator>
    <x:unitDenominator><x:measure>x:shares</x:measure></x:unitDenominator>
    </x:divide></x:unit>{inner}</html>"""


def tag(raw="2.34", attrs="", kind="Diluted"):
    return (f'<ix:nonFraction name="g:EarningsPerShare{kind}" contextRef="C" unitRef="U" '
            f'decimals="2" {attrs}>{raw}</ix:nonFraction>')


def scan(html):
    pytest.importorskip("lxml.etree")
    return eps.scan(html, dict(cik=1234))


def test_strict_xml_registered_namespace_entity_dimension_and_currency():
    doc = fixture(tag())
    assert scan(doc)[0]["signed"] == "2.34"
    assert scan(doc.replace("0000001234", "0000001214"))[0]["state"] == "other_entity"
    assert scan(doc.replace("c:USD", "c:JPY"))[0]["state"] == "wrong_unit"
    assert scan(doc.replace("fasb.org", "example.test"))[0]["state"] == "taxonomy"
    assert scan(fixture(tag(), "<x:segment/>"))[0]["state"] == "dimension"
    assert scan(doc.replace("<x:period>", "<x:scenario/><x:period>"))[0]["state"] == "dimension"
    with pytest.raises(DataQualityError):
        scan(doc.replace("<x:context", '<x:context id="C"/><x:context'))
    with pytest.raises(DataQualityError):
        scan("<!DOCTYPE html>" + doc)


@pytest.mark.parametrize("raw,attrs,state,value", [
    ("2.13", 'sign="-" scale="1"', "parsed", "-21.3"),
    (".45", 'scale="-2"', "parsed", "0.0045"),
    ("1,137.20", 'format="t:num-dot-decimal"', "parsed", "1137.2"),
    ("\u2014", 'format="t:fixed-zero"', "parsed", "0"),
    ("\u2014", "", "unsupported_value", None),
    ("-1.20", "", "unsupported_value", None),
    ("1.30", 'format="g:num-dot-decimal"', "unsupported_format", None),
    ("1", 'xsi:nil="true"', "nil", None),
    ("0.50", 'sign="+"', "unsupported_attributes", None),
    ("1,00", 'format="t:num-dot-decimal"', "unsupported_value", None),
    ("<span>1</span>", "", "unsupported_content", None),
])
def test_signed_values_and_explicit_transformations(raw, attrs, state, value):
    row, = scan(fixture(tag(raw, attrs)))
    assert (row["state"], row["signed"]) == (state, value)


def term(**changes):
    return dict(dict(concept="diluted", start="2024-01-01", end="2024-03-31", signed="2.34",
                     decimals="2", state="parsed", hidden=False), **changes)


def pick(*facts):
    return eps.select(facts, "diluted", "10-Q", "2024-03-31")


def test_duplicate_values_ytd_multiple_periods_and_invalid_units_never_break_ties():
    same = term()
    assert pick(same, same, term(concept="basic", signed="5"))["state"] == "unique"
    assert pick(term(hidden=True))["state"] == "hidden_only"
    assert pick(term(start="2023-10-01"))["state"] == "duration_only"
    assert pick(same, term(start="2024-01-02"))["state"] == "different_starts"
    assert pick(same, term(state="wrong_unit"))["state"] == "incomplete"
    assert pick(same, term(signed="2.341"))["state"] == "conflicting_values"
    assert pick(term(end="2024-04-01"))["state"] == "missing"
    assert not eps.valid_term("10-K", "2024-01-01", "2024-03-31")
    assert eps.valid_term("10-K", "2024-01-01", "2024-12-31")


def test_prior_and_subsequent_comparative_must_have_same_duration():
    prior = pick(term())
    assert eps.compare(prior, pick()) == "comparison_missing"
    assert eps.compare(pick(), prior) == "earlier_missing"
    assert eps.compare(prior, pick(term(start="2023-12-30"))) == "different_period"
    assert eps.compare(prior, pick(term(signed="2.35"))) == "different"
    assert eps.compare(prior, pick(term())) == "same"


def test_nested_amounts_have_separate_concepts_and_explicit_hidden_status():
    rows = scan(fixture("<ix:hidden>" + tag(tag(kind="Basic")) + "</ix:hidden>"))
    assert [r["concept"] for r in rows] == ["diluted", "basic"]
    assert all(r["signed"] == "2.34" and r["hidden"] for r in rows)
