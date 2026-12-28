import pytest

from deepstock.data.store import DataQualityError

from scripts.report_sec_periodic_complete_years import check_date, confirm, pin, select


def example():
    current = dict(cik=1, accession="a", form="10-K", period="2023-12-31", filed="2024-02-02",
                   accepted="2024-02-02T12:00:00+00:00", url="a")
    earlier = dict(current, accession="b", period="2022-12-31", filed="2023-02-01",
                   accepted="2023-02-01T12:00:00+00:00", url="b")
    keys = [pin(current), pin(earlier)]
    event = dict(cik=1, accession="a", form="10-K", report=keys[0], older=keys[1:], first=2, linked=False)
    member = dict(keys=keys, source=pin(event), cik=1, form="10-K", first=2, status="missing_both", missing=keys,
                  mapping=dict(state="unique", day="2024-02-29", identity="issuer"), group="same_issuer")
    return event, member, dict(zip(keys, [current, earlier], strict=True))


def test_period_precedes_filing_year():
    assert check_date(*example()) == 365


@pytest.mark.parametrize("key,value", [("cik", 2), ("first", 3), ("form", "10-Q"), ("source", "bad")])
def test_member_or_clock_cannot_change(key, value):
    event, member, docs = example()
    member[key] = value
    with pytest.raises(DataQualityError):
        check_date(event, member, docs)


def test_an_absent_year_needs_a_reason():
    _, member, docs = example()
    with pytest.raises(DataQualityError):
        select(member["keys"], member, {}, {}, {}, docs)
    member["mapping"].update(state="not_member", identity=None)
    assert select(member["keys"], member, {}, {}, {}, docs) == ("not_member", [], None)


def test_different_source_or_lost_prior():
    _, member, docs = example()
    keys = member["keys"]
    with pytest.raises(DataQualityError):
        select(keys, member, {keys[0]: {}}, {}, {}, docs)
    with pytest.raises(DataQualityError):
        select(keys, member, {keys[0]: {}}, {}, {keys[0]: {"x": 1}}, docs)


def test_new_pair_may_not_use_quarterly_correction():
    _, member, docs = example()
    keys = member["keys"]
    last = dict(cik=1, first=2, form="10-K", keys=keys, comparison=dict(old={}, new={}, before="annual"),
                documents=[dict(reading=dict(gain=False, original="a", revised="a")) for _ in keys])
    assert select(keys, member, {}, {}, {keys[0]: last}, docs) == ("new", last["documents"], "annual")
    last["documents"][0]["reading"]["gain"] = True
    with pytest.raises(DataQualityError):
        select(keys, member, {}, {}, {keys[0]: last}, docs)


def evidence():
    event, member, docs = example()
    a, b = ordered = list(docs.values())
    papers = [dict(input=k, accepted=v["accepted"]) for k, v in docs.items()]
    detail = dict(source=pin(dict(current=a, candidates=[b])), form="10-K", gap=365, status="matched",
                  flags=dict(sole_registrant=True, mdna_linked=True, risk_linked=False, both_linked=False))
    result = dict(details=detail, same=True, risk=False, mdna=True, both=False)
    return event, result, papers, 365, ordered


def test_joint_requires_two_independent_sections():
    items = evidence()
    confirm(*items)
    items[1]["both"] = True
    with pytest.raises(DataQualityError):
        confirm(*items)


@pytest.mark.parametrize("key", ["accepted", "input"])
def test_receipt_or_acceptance_cannot_be_substituted(key):
    items = evidence()
    items[2][1][key] = items[2][0][key]
    with pytest.raises(DataQualityError):
        confirm(*items)
