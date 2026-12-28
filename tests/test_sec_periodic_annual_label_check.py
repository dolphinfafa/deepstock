"""Test reporting-year conventions independently of cover and citation dates."""
import pytest

from deepstock.data.store import DataQualityError


from scripts.report_sec_periodic_annual_label_check import classify, cover, referral


A = dict(form="10-K", period="2022-12-31", filed="2023-02-24")
DETAIL = dict(status="common", quarter="FY", hidden={"year": 1}, year=2021, calendar_difference=-1, days=365)


@pytest.mark.parametrize("end,days,year,tag", [
    ("2022-12-31", 365, 2021, "december_conflict"), ("2023-12-31", 365, 2021, "december_conflict"),
    ("2023-12-31", 365, 2023, "same"), ("2023-01-28", 364, 2022, "weekly_calendar"),
    ("2024-02-03", 371, 2023, "weekly_calendar"), ("2023-01-28", 365, 2022, "other"),
])
def test_annual_context(end, days, year, tag):
    facts = dict(DETAIL, year=year, days=days, calendar_difference=year-int(end[:4]))
    assert classify(dict(A, period=end), facts) == tag
    with pytest.raises(DataQualityError):
        classify(dict(A, period=end), dict(facts, hidden={}))
    with pytest.raises(DataQualityError):
        classify(dict(A, period=end), dict(facts, calendar_difference=1))


def test_original_form_and_period_required():
    clause = "For the fiscal year ended December 31, 2022"
    assert cover(clause, A) == A["period"]
    q = dict(form="10-Q", period="2024-03-31")
    assert cover("Quarterly period ended March 31, 2024", q) == q["period"]
    for value in (clause+" "+clause, clause.replace("2022", "2021"), "x"*3500+clause):
        with pytest.raises(DataQualityError):
            cover(value, A)
    with pytest.raises(DataQualityError):
        cover(clause, q)


@pytest.mark.parametrize("part,kind", [
    ("for the year ended December 31, 2022", "end"), ("filed on February 24, 2023", "filed"),
    ("for the year ended Dec 31, 2022 filed with the SEC on February 24, 2023", "both"),
])
def test_citations_by_literal_information(part, kind):
    assert referral("Form 10-K "+part, A) == kind
    with pytest.raises(DataQualityError):
        referral("Form 10-K/A "+part, A)
    with pytest.raises(DataQualityError):
        referral("Form 10-K "+part, dict(A, filed="", period=""))
