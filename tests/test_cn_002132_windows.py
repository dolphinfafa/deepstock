"""Synthetic controls for the strictly eligible version on each date."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_002132_windows import DAYS, PERIOD, vintage, windows

REPORTS = [dict(publication=d, token=k) for d, k in zip(DAYS, ("first", "new"), strict=True)]


def test_disclosure_is_ineligible_on_its_own_day():
    assert vintage("20141028") is None
    assert vintage("20141029") == vintage("20150323") == 0
    assert vintage("20150324") == 1


def test_term_moves_from_current_to_interim_without_rewriting_the_past():
    before = ["current", PERIOD, DAYS[0], "first"]
    after = ["interim", PERIOD, DAYS[1], "new"]
    timeline = [("20141028", []), ("20150323", [before]), ("20151030", [after])]
    result = windows(timeline, REPORTS)
    assert [r[3] for r in result] == [0, 1]
    assert [r[1] for r in result] == ["current", "interim"]


def test_no_leakage_or_relabelling():
    early = ["current", PERIOD, DAYS[0], "new"]
    late = ["current", PERIOD, DAYS[1], "new"]
    for cut, terms in (("20150320", [early]), ("20150323", [late]), ("20150331", [early]),
                       ("20150331", [late, late]), ("20141028", [early]),
                       ("20150331", [["annual", *late[1:]]])):
        with pytest.raises(DataQualityError):
            windows([(cut, terms)], REPORTS)
    with pytest.raises(DataQualityError):
        windows([], REPORTS[::-1])
