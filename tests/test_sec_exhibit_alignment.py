import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_exhibit_alignment as audit


def source():
    def columns(end):
        return [dict(version="v", end=end, form="10-Q", kind=k, amount=audit.token(str(i + 1)))
                for i, k in enumerate(audit.KINDS)]
    view = dict(end="2024-03-31", main=columns("2024-03-31"), prior=columns("2023-03-31"),
                lag_days=28, strict=True, paired=True)
    filings = dict(current=dict(period="2024-03-31", form="10-Q"),
                   candidates=[dict(period="2023-03-31", form="10-Q")])
    eps = {k: {role: dict(state="unique", end=view["end"] if role == "current" else view["prior"][0]["end"],
                          signed=str(i + 1)) for role in ("current", "prior", "copy")}
           for i, k in enumerate(audit.KINDS)}
    eps["all_single"] = True
    return view, filings, eps


def status(view, filings, eps):
    return audit.compare("10-Q", view, dict(source=None), filings, eps)


def test_same_year_end_cannot_supply_a_quarter():
    view, filings, eps = source()
    filings["current"]["form"] = "10-K"
    check = status(view, filings, {})
    assert check["status"] == "other_duration" and check["current_end"] and not check["values"]
    filings["current"] = None
    assert status(view, filings, {})["status"] == "no_report"


def test_aligned_periods_before_values():
    view, filings, eps = source()
    assert status(view, filings, eps)["status"] == "matched"
    filings["candidates"][0]["period"] = "2023-03-30"
    assert status(view, filings, eps)["status"] == "other_prior"
    filings["candidates"] = []
    assert status(view, filings, eps)["status"] == "no_earlier"
    filings["current"]["period"] = "2024-03-30"
    assert status(view, filings, {})["status"] == "other_end"


def test_competing_issuers_and_missing_concepts_are_distinct_from_amount_differences():
    view, filings, eps = source()
    eps["all_single"] = False
    assert status(view, filings, eps)["status"] == "multiple_issuers"
    eps["all_single"] = True
    eps["basic"]["prior"]["state"] = "missing"
    assert status(view, filings, eps)["status"] == "unresolved"
    eps["diluted"]["copy"]["signed"] = "-2"
    check = status(view, filings, eps)
    assert check["status"] == "different" and check["values"]["prior"]["basic"] == "unresolved"
    assert check["values"]["copy"]["diluted"] == "different"


def test_reordered_cells_and_different_receipt():
    view, filings, eps = source()
    view["prior"].reverse()
    assert status(view, filings, eps)["status"] == "matched"
    view["prior"][0]["version"] = "other"
    with pytest.raises(DataQualityError):
        status(view, filings, eps)
