"""Only prior, exact, unambiguous identity evidence can complete every missing role."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_interval_links import compare, counts, prospects

SUBJECT = dict(code="000123", organization="o", company="word", day="20161025",
               period="20160930", status="unmarked")
ENTRY = dict(code="000123", organization="o", day="20160809", period="20160630", path="a", role="summary")
GROUP = dict(complete=True, marked=False, tied=False, both=True, items=[ENTRY, dict(ENTRY, path="b", role="full")])
NAMES = {"word": {("000123", "o")}}
DIRECT = dict(pdfium=dict(legal="word"), pypdf=dict(legal="word"), name="word", status="direct",
              form="summary", complete=True, valid=True)
RECORDS = {"a": DIRECT, "b": dict(DIRECT, form="full")}


def decision(inputs=RECORDS, names=NAMES, blocked=(), **updates):
    return compare(SUBJECT, "20160630", dict(GROUP, **updates), inputs, names, blocked)


def test_one_earlier_conflict_withholds_the_whole_period():
    assert decision()["accepted"]
    assert not decision(blocked=["20160630"])["accepted"]
    assert not decision(names={"word": {("000123", "o"), ("000124", "p")}})["accepted"]
    for change in [dict(status="conflict"), dict(pdfium=dict(legal="different")),
                   dict(complete=False), dict(form="summary")]:
        assert not decision(dict(RECORDS, b=dict(RECORDS["b"], **change)))["accepted"]
    for change in (dict(complete=False), dict(tied=True), dict(both=False), dict(marked=True)):
        assert not decision(**change)["accepted"]
    with pytest.raises(DataQualityError):
        decision(items=[dict(ENTRY, day=SUBJECT["day"])])


def test_missing_counterpart_and_combined_monthly_impact():
    waiting = decision({"a": DIRECT})
    assert not waiting["accepted"] and waiting["possible"] and waiting["missing"] == ["b"]
    facts = {"one": {"20160630": waiting}, "two": {"20160630": decision()}}
    packet = dict(cases={"x": {"d": dict(paths=["one", "two"], normal=True),
                               "e": dict(paths=["one", "unknown"], normal=True),
                               "f": dict(paths=["two"], normal=False)}}, files={"b": GROUP["items"][1]})
    actual, additional = prospects(packet, facts)
    assert actual == {("x", "d"): ["one"]} and list(additional) == ["b"]
    outcomes = counts(packet, facts)["layers"]
    assert outcomes["with_missing"]["cases"] == 2 and outcomes["current"]["cases"] == 1
