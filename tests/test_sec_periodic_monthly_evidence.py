import pytest

from deepstock.data.store import DataQualityError

from scripts import report_sec_periodic_monthly_evidence as study


def document(unchanged=False):
    return dict(identity="single", mdna=dict(words=210, status="long"),
                risk=dict(words=251, status="unchanged_wording" if unchanged else "long", unchanged=unchanged))


def link(value):
    return dict(mdna=dict(status="both"), risk=dict(status=value))


@pytest.mark.parametrize("changed,target,linked", [
    (True, "both", True), (True, "start_only", False), (False, "both", False),
])
def test_require_both_original_sides(changed, target, linked):
    a, b = document(), document(not changed)
    old = dict(study.pair_flags(a, b), mdna_linked=True, risk_linked=linked, both_linked=linked)
    out = study.structure(a, b, [link("both"), link(target)], old)
    assert out["risk_linked"] == out["both_linked"] == linked
    assert out["risk_unchanged_either"] != changed
    with pytest.raises(DataQualityError):
        study.structure(a, b, [link("both"), link(target)], dict(old, risk_linked=not linked))


def test_missing_comparator_stays_in_the_denominator():
    event = dict(index=12)
    month = dict(index=12, cik="5", month=7, fiscal="no_pair", reports=1, status="no_pair", both=False)
    old = dict(status="no_pair", source=study.pin(event))
    item = study.combine(event, month, old, None, {}, {})
    assert item["reports"] == 1 and "flags" not in item
    assert study.counts([item])["matched"]["pairs"] == 0
    with pytest.raises(DataQualityError):
        study.combine(event, month, dict(old, flags={}), None, {}, {})


def test_provenance_is_preserved_when_issuer_repeats():
    a = document()
    flags = dict(study.pair_flags(a, a), mdna_linked=True, risk_linked=True, both_linked=True)
    row = dict(first=2, cik="1", flags=flags, cited=False, printed=False, mapped=False, combined=False)
    profile = study.profile([row, dict(row, first=3), dict(row, first=3)])
    assert profile["pairs"] == 3 and profile["issuers"] == profile["repeated"] == 1
    assert profile["months"] == 2 and profile["collisions"] == 1


def test_single_and_fiscal_filters_independent_of_citations():
    event = dict(index=6, current={"url": "c"}, candidates=[{"url": "p"}])
    month = dict(index=6, cik="2", month=2, fiscal="conflict", reports=2, status="quarterly", both=True,
                 combined=True, current="identity", original=True, multiple=False, historical={"first": None},
                 available=dict(first=2, anchored=2, by_end=True))
    item = document(True)
    old = dict(status="conflict", source=study.pin(event),
               flags=dict(study.pair_flags(item, item), mdna_linked=True, risk_linked=False, both_linked=False))
    sections, links = {k: item for k in "cp"}, {k: link("both") for k in "cp"}
    cited = dict(index=6, combined=True, mapped=True, printed=True)
    result = study.combine(event, month, old, cited, sections, links)
    assert result["combined"] and not result["single_match"] and not result["flags"]["risk_linked"]
    with pytest.raises(DataQualityError):
        study.combine(event, dict(month, historical={"first": 2}), old, cited, sections, links)
