"""Keep text, issuer fiscal-year declarations and publication clocks separate."""
import pytest

from deepstock.data.store import DataQualityError

from scripts.report_sec_periodic_fiscal_check import calendar, labelled, printed


TEXT = """Quarterly period ended March 31, 2023. Three months ended March 31, 2023.
     Our Annual Report on Form 10-K for the year ended December 31, 2022.
     The three months ended March 31, 2022 were the comparative period."""


def test_current_cover_and_previous_report_are_separate():
    result = printed(TEXT, 2023)
    assert result["annual"] == result["quarter"] == result["prior_quarter"] == 1
    assert not result["change_markers"]
    assert printed(TEXT+" We changed our fiscal year.", 2023)["change_markers"] == 1


@pytest.mark.parametrize("bad", [
    TEXT+TEXT, TEXT.replace("2023", "2022", 1), TEXT.replace("Form 10-K", "Form 8-K").replace("Annual Report", "Review"),
    TEXT.replace("December 31, 2022", "December 31, 2023"), TEXT.replace("Three months", "Six months"),
])
def test_cover_and_annual_reference_required(bad):
    with pytest.raises(DataQualityError):
        printed(bad, 2023)


def test_preserve_later_and_earlier_submissions():
    rows = []
    for year in (2022, 2023, 2024):
        for i, part in enumerate(("03-31", "06-30", "09-30", "12-31")):
            if (year, part) == (2024, "12-31"):
                break
            rows.append(dict(period=f"{year}-{part}", form="10-Q" if i < 3 else "10-K", cik=10,
                             filed=f"{year}-{int(part[:2])+1:02d}-13" if i < 3 else f"{year+1}-02-28"))
    history = dict(enumerate(rows))
    result = calendar(history, rows[8], rows[4])
    assert result["periods"] == 11 and result["filed_after"] == 2 and result["filed_before"] == 8
    history[4] = dict(rows[4], cik=11)
    with pytest.raises(DataQualityError):
        calendar(history, rows[8], rows[4])


def test_fiscal_year_can_disagree_with_end_but_must_reproduce_inline_label():
    text = """<html xmlns:ix="http://www.xbrl.org/2013/inlineXBRL" xmlns:d="http://xbrl.sec.gov/dei/2023"
        xmlns:x="http://www.xbrl.org/2003/instance">
        <x:context id="a"><x:entity><x:identifier scheme="http://www.sec.gov/CIK">10</x:identifier></x:entity>
        <x:period><x:startDate>2023-01-01</x:startDate><x:endDate>2023-03-31</x:endDate></x:period></x:context>
        <ix:hidden><ix:nonNumeric name="d:CurrentFiscalYearEndDate" contextRef="a">--12-31</ix:nonNumeric>
        <ix:nonNumeric name="d:DocumentFiscalPeriodFocus" contextRef="a">Q1</ix:nonNumeric>
        <ix:nonNumeric name="d:DocumentFiscalYearFocus" contextRef="a">2022</ix:nonNumeric></ix:hidden>
        <p>"""+TEXT+"""</p></html>"""
    row = dict(period="2023-03-31", cik=10)
    saved = dict(year=2022, quarter="Q1", sole=True)
    item = labelled(text, row, saved)
    assert item["end_year"] == 2023 and item["stated_year"] == 2022
    with pytest.raises(DataQualityError):
        labelled(text, row, dict(saved, year=2023))
    with pytest.raises(DataQualityError):
        labelled(text.replace("--12-31", "--03-31"), row, saved)
