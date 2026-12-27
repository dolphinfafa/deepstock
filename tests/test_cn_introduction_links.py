"""Test issuer conditions independently of the prior period and original month count."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_introduction_links import compare_layers, establish

SUBJECT = dict(code="000123", organization="o", status="unmarked", day="20141030", period="20140930")
ALIASES = {"a": {("000123", "o")}}
RESULT = dict(result="direct", word="a", compatible=True, matching=["layout", "pdfium"])


def test_competing_organization_and_incomplete_reading():
    assert establish(SUBJECT, RESULT, ALIASES, None, {}, {})["resolved"]
    names = {"a": {("000123", "o"), ("000127", "p")}}
    assert establish(SUBJECT, RESULT, names, None, {}, {})["result"] == "ambiguous_name"
    with pytest.raises(DataQualityError):
        establish(SUBJECT, dict(RESULT, matching=["layout", "raw"]), ALIASES, None, {}, {})
    with pytest.raises(DataQualityError):
        establish(dict(SUBJECT, status="revised"), RESULT, ALIASES, None, {}, {})


def test_name_requires_a_prior_direct_code_and_no_counterpart_warning():
    candidate = dict(code="000123", organization="o", day="20140813", period="20140630", path="cover")
    review = dict(RESULT, result="name_only")
    identity = dict(legal="a", printed="label")
    folder = {"cover": dict(candidate, verdict="standard", layout=identity, raw=identity, anchor=True)}
    group = dict(chosen=[candidate], warnings=[])
    assert establish(SUBJECT, review, ALIASES, group, folder, {})["resolved"]
    missing = establish(SUBJECT, review, ALIASES, group, {}, {})
    assert not missing["resolved"] and missing["missing"] == ["cover"]
    group["warnings"] = [["20140630", "summary", 2]]
    assert not establish(SUBJECT, review, ALIASES, group, folder, {})["resolved"]


def test_preserve_earlier_role_denominator():
    prior = dict(code="000123.SZ", cutoff="20141031", normal=True, now=False, paths=["source"])
    current = dict(prior, now=True)
    assert compare_layers([current], [prior]) == [dict(current, prior=False)]
    with pytest.raises(DataQualityError):
        compare_layers([prior], [current])
    with pytest.raises(DataQualityError):
        compare_layers([dict(current, paths=["replacement"])], [prior])
