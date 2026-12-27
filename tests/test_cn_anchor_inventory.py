"""Count a recovery prospect only when all of its otherwise unresolved roles can be covered."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_anchor_inventory import collect_links, prospects, unsupported


def test_missing_forms_and_complete_case_upper_bound_are_distinct():
    old = {"A": dict(result="none", excluded=["20131231"], absent=["x", "y"]),
           "B": dict(result="none", excluded=[], absent=["z"]),
           "C": dict(result="other_code", excluded=[], absent=["z"])}
    entries = {k: {"period": p} for k, p in [("x", "20131231"), ("y", "20140630"), ("z", "20120630")]}
    forms, possible = prospects([{"A", "B"}, {"B", "C"}, {"A", "new"}, {"B"}, set()], old, entries)
    assert forms == {"A": ["y"], "B": ["z"]}
    assert possible == [0, 3]


def test_block_earlier_claim_from_same_date_organization_or_incompatible_period():
    people = {"u": dict(code="000123", day="20150611", period="20141231", organization="abc")}
    entry = dict(code="000123", day="20140819", period="20140630", organization="abc",
                 path="finalpage/2014-08-19/100.PDF")
    assert collect_links(people, {"u": {"chosen": [entry]}}) == {entry["path"]: entry}
    for patch in (dict(organization="x"), dict(day="20150611", path="finalpage/2015-06-11/100.PDF"),
                  dict(period="20141231"), dict(code="000124"), dict(day="20140818")):
        with pytest.raises(DataQualityError):
            collect_links(people, {"u": {"chosen": [{**entry, **patch}]}})


def test_inferred_and_unexamined_identities_are_not_interchangeable():
    row = dict(fields={"one": {"paths": {"exact": ["x", "y"]}}, "two": {"paths": {"exact": ["y", "z"]}}})
    docs = {k: dict(identity="unknown") for k in "xyz"}
    old = {"x": dict(routes=dict(combined=True)), "y": dict(routes=dict(combined=False))}
    assert unsupported(row, docs, old) == {"y", "z"}
