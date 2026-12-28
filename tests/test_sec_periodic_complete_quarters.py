import pytest

from deepstock.data.store import DataQualityError

from scripts.report_sec_periodic_complete_quarters import choose, pin, reconcile_clock, validate


def rows(first=2, gap="2023-01-01", state="unique"):
    current = dict(cik=1, form="10-Q", filed="2024-02-01", period="2024-01-01",
                   url="current", accepted="2024-02-01T14:00:00+00:00", accession="a")
    old = dict(current, period=gap, url="prior", filed="2023-02-04", accepted="2023-02-04T14:00:00+00:00",
               accession="b")
    keys = [pin(current), pin(old)]
    event = dict(report=keys[0], older=keys[1:], first=2, cik=1, form="10-Q", accession="a")
    bar = dict(source=pin(event), keys=keys, first=first, form="10-Q", cik=1, review_needed=state != "unique",
               mapping=dict(identity="aa" if state == "unique" else "", state=state, day="2024-02-29"),
               group="same_issuer", status="missing_both", missing=keys)
    prior = dict(source=pin(event), keys=keys, first=2, cik=1, observed=[], comparison=None, group="missing",
                 amendments=[])
    return event, bar, prior, {keys[0]: current, keys[1]: old}


def test_original_and_prior_periods():
    assert reconcile_clock(*rows()) == 365


@pytest.mark.parametrize("kw", [dict(first=3), dict(gap="2023-02-02"), dict(state="other")])
def test_out_of_scope_period_key_or_month(kw):
    with pytest.raises(DataQualityError):
        reconcile_clock(*rows(**kw))


def test_member_clock_cannot_move():
    parts = rows()
    parts[1]["mapping"]["day"] = "2024-03-01"
    with pytest.raises(DataQualityError):
        reconcile_clock(*parts)


@pytest.mark.parametrize("state", ["multi_class", "unmapped", "not_member"])
def test_missing_both_with_reason(state):
    _, bar, prior, _ = rows(state=state)
    assert choose(prior, bar, None) == (state, [], None)


def test_ordinary_missing_pair_is_an_error():
    _, bar, prior, _ = rows()
    with pytest.raises(DataQualityError):
        choose(prior, bar, None)
    prior["observed"] = prior["keys"][:1]
    with pytest.raises(DataQualityError):
        choose(prior, bar, None)


def test_held_filing_cannot_be_replaced():
    _, bar, prior, _ = rows()
    bar["status"] = "both_verified"
    prior.update(observed=prior["keys"], group="earlier", comparison={"version": "held"})
    assert choose(prior, bar, None) == ("earlier", prior["keys"], prior["comparison"])
    with pytest.raises(DataQualityError):
        choose(prior, bar, {})


def test_one_current_without_prior_is_retained():
    _, bar, prior, _ = rows()
    bar["status"] = "no_prior"
    keys = prior["keys"][:1]
    prior.update(keys=keys, observed=keys, group="linked")
    assert choose(prior, bar, None) == ("no_prior", keys, None)


def test_only_matching_new_pair_closes_gap():
    _, bar, prior, _ = rows()
    docs = [dict(input=k, reading=dict(target=k)) for k in prior["keys"]]
    addition = dict(keys=prior["keys"], cik=1, form="10-Q", first=2, documents=docs, amendments=[],
                    comparison=dict(sections=[pin(d["reading"]) for d in docs]))
    assert choose(prior, bar, addition) == ("new", prior["keys"], addition["comparison"])
    addition["amendments"] = [dict(source="later")]
    with pytest.raises(DataQualityError):
        choose(prior, bar, addition)


def pair():
    current, older = rows()[3].values()
    detail = dict(source=pin(dict(current=current, candidates=[older])), gap=365, status="matched",
                  form="10-Q", flags=dict(sole_registrant=1, mdna_linked=True, risk_long=1))
    report = dict(details=detail, risk=False, both=False, same=True, mdna=True)
    old = dict(links=[True, False], risk=False, qualified=False, both=False)
    new = dict(links=[True, True], risk=True, qualified=True, both=True)
    return dict(before=report, old=old, new=new, lengths=["long"]*2, sections=["a", "b"]), current, older, 365


def test_links_may_improve_without_a_changed_original():
    validate(*pair())


@pytest.mark.parametrize("field,value", [("links", [False, True]), ("both", False), ("qualified", False)])
def test_reject_lost_destination_or_inconsistent_measurement(field, value):
    args = pair()
    args[0]["new"][field] = value
    with pytest.raises(DataQualityError):
        validate(*args)
