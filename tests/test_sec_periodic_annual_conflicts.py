import pytest

from deepstock.data.store import DataQualityError
from scripts.report_sec_periodic_annual_conflicts import sequence, visible


def cover(year):
    return (f"[\u2612] Annual report pursuant to section 13. For the fiscal year ended December 31, {year} "
            f"[\u2610] Transition report pursuant to section 13. Years ended December 31, {year-1}.")


def test_compare_cover_and_transition_box_without_counting_label_as_change():
    result = visible(cover(2022), 2022)
    assert result["annual_checked"] and not result["transition_checked"]
    assert result["current"] == result["previous"] == 1 and result["body_change_markers"] == 0
    with pytest.raises(DataQualityError):
        visible(cover(2022), 2021)
    with pytest.raises(DataQualityError):
        visible(cover(2022).replace("\u2610", "\u2612"), 2022)
    with pytest.raises(DataQualityError):
        visible(cover(2022).replace("2021", "2022"), 2022)
    with pytest.raises(DataQualityError):
        visible(cover(2022)+cover(2022), 2022)


def test_do_not_consider_subsequent_quarters_available():
    rows = []
    for year in range(2022, 2025):
        for mmdd, period, kind in (("02-28", f"{year-1}-12-31", "10-K"), ("05-01", f"{year}-03-31", "10-Q"),
                                   ("08-01", f"{year}-06-30", "10-Q"), ("11-01", f"{year}-09-30", "10-Q")):
            rows.append(dict(cik=18, filed=f"{year}-{mmdd}", period=period, form=kind))
    data = sequence(rows, rows[8], rows[4])
    assert data["available_before_current"] == 8 and data["later_only"] == 3
    with pytest.raises(DataQualityError):
        sequence(rows[:-1], rows[8], rows[4])
    rows[5]["cik"] = 37
    with pytest.raises(DataQualityError):
        sequence(rows, rows[8], rows[4])
