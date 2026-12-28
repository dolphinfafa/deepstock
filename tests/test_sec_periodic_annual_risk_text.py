"""Keep the two types of document, their years and both sets of boundaries separate."""
import pytest

from deepstock.data.store import DataQualityError


from scripts.report_sec_periodic_annual_risk_text import compare, counts, events, pin, timing


CURRENT = dict(cik=1, accession="a", url="aa", period="2023-12-31", form="10-K", filed="2024-02-10",
               accepted="2024-02-10T15:30:00+00:00")
PRIOR = dict(CURRENT, accession="b", url="bb", period="2022-12-31", filed="2023-02-14",
             accepted="2023-02-14T15:30:00+00:00")
Q = dict(CURRENT, accession="c", url="cc", form="10-Q", period="2024-03-31", filed="2024-05-07",
         accepted="2024-05-07T13:30:00+00:00")
META = dict(status="common", year=2024, quarter="Q1")
DETAIL = dict(fiscal=dict(status="common", year=2023, quarter="FY"), identity="single", same=True,
              risk=dict(words=900, status="long"), navigation=dict(status="both"))
BEFORE = dict(DETAIL, fiscal=dict(DETAIL["fiscal"], year=2022))
OLD = dict(both_linked=True, both_sole=True, matched=True, qualified=False)
READINGS = [dict(annual=k, fiscal=True, matching=True, gap=91) for k in ("aa", "bb")]


def test_year_lag_and_same_accounting_cycle():
    actual = timing(Q, CURRENT, DETAIL, META)
    assert actual["gap"] == 91 and actual["matching"]
    assert not timing(Q, CURRENT, DETAIL, dict(META, year=2023))["matching"]
    assert not timing(Q, CURRENT, dict(DETAIL, fiscal={"status": "unresolved"}), META)["fiscal"]


@pytest.mark.parametrize("change", [dict(cik=2), dict(form="10-K/A"), dict(period=Q["period"]), dict(filed=Q["filed"]),
                                    dict(accepted=Q["accepted"])])
def test_dates_have_to_precede_quarter(change):
    with pytest.raises(DataQualityError):
        timing(Q, dict(CURRENT, **change), DETAIL, META)


def evaluate(info=BEFORE, prev=OLD, report=PRIOR, readings=READINGS):
    return compare([CURRENT, report], [DETAIL, info], readings, prev)


def test_qualification_and_quarterly_objections():
    assert evaluate()["unqualified"]
    changed = evaluate(prev=dict(OLD, qualified=True))
    assert changed["combined"] and not changed["unqualified"]
    for k in ("both_sole", "both_linked"):
        other = evaluate(prev=dict(OLD, **{k: False}))
        assert other["annual"] and not other["quarter"] and not other["combined"]


@pytest.mark.parametrize("issue,attribute", [
    (dict(same=False), "mapped"), (dict(navigation=dict(status="start_only")), "mapped"),
    (dict(identity="multiple_registrants"), "single"), (dict(fiscal=dict(BEFORE["fiscal"], year=2023)), "fiscal"),
    (dict(risk=dict(words=None, status="unbounded")), "bounded"), (dict(risk=dict(words=10, status="short")), "long"),
])
def test_annual_boundary_or_year_conflict_remains_in_denominator(issue, attribute):
    result = evaluate(dict(BEFORE, **issue))
    assert not result[attribute] and not result["annual"] and not result["combined"]


def test_reversed_and_mismatched_targets():
    with pytest.raises(DataQualityError):
        evaluate(readings=READINGS[::-1])
    with pytest.raises(DataQualityError):
        evaluate(report=dict(PRIOR, cik=2))
    result = evaluate(report=dict(PRIOR, period="2021-12-31"))
    assert not result["periodic"] and not result["dates"]
    assert not evaluate(readings=[dict(READINGS[0], matching=False), READINGS[1]])["dates"]


def test_unpaired_and_annual_events_retained():
    pair = dict(index=2, current=None, candidates=[])
    old = dict(source=pin(pair), status="no_current")
    row = dict(index=2, previous=pin(old), status="no_current", annuals=[])
    output = events([pair], dict(events=[row]), dict(pairs=[old]), {}, {})
    assert output == [dict(index=2, source=pin(row), status="no_current")]
    with pytest.raises(DataQualityError):
        events([pair], dict(events=[dict(row, annuals=["x"])]), dict(pairs=[old]), {}, {})


def test_counts_keep_all_denominators():
    item = dict(status="quarterly", both=True, unchanged=True, qualified=False, risk_long=False,
                both_linked=True, both_sole=True, **evaluate())
    only = dict(item, both=False, one=True, combined=False, annual=False, unqualified=False)
    result = counts(dict(records={"a": DETAIL, "b": BEFORE}, links={"aa": READINGS[0]},
                         events=[item, only, dict(status="annual")]))
    assert result["pairs"]["all"]["total"] == 2 and result["pairs"]["all"]["combined"] == 1
    assert result["annuals"]["gaps"] == {365: 1}
