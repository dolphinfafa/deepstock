"""Rounding coincidences, missing quotes and source identities within a single exchange date."""
from scripts import report_cn_band_denominators as denominators
from scripts.report_cn_preclose import identities


def test_one_fen_coincidence_is_not_distinct():
    assert denominators.mixed(1005, 1006, 1106, 905) == {"10": ["current_upper", False]}
    assert denominators.mixed(1000, 1030, 1100, 927) == {"10": ["current_upper", True]}
    assert denominators.mixed(1000, 1030, 1133, 900) == {"10": ["prior_upper", True]}
    assert denominators.mixed(1000, 1030, 1050, 979) == {"5": ["current_upper", True]}
    assert denominators.mixed(1000, 1000, 1100, 900) == {}
    assert denominators.mixed(1000, 1030, 1100, -1) == {}


def test_prior_required_for_factor_and_close():
    code = "000001.SZ"
    hist = {code: (1000, 19.7)}

    def check(prior, same_code=True, first=False, previous="20141113"):
        return denominators.compare_row(code, first, previous, (990, 20.5), prior, same_code)
    assert check(hist) == ("lower", "changed", 1000)
    assert check(hist, False) == ("identity", "none", None)
    assert check({}) == ("missing", "none", None)
    assert check({}, first=True) == ("listing", "none", None)
    assert check(hist, previous=None) == ("start", "none", None)


def test_prior_current_code_must_not_bridge_the_exchange_change():
    names = [dict(ts_code="001872.SZ", list_date="19930505", delist_date=None)]
    expected = {"000022.SZ": "19930505"}
    assert identities(names, "20110620", "20110617") == expected
    assert identities(names, "20181226", "20181225") == {"001872.SZ": "20181226"}


def test_different_weekdays_and_frozen_slot_membership():
    keys = {"SH": {"20141205"}}
    fields = denominators.labels("20141205", "SH", "sessions_2_to_5", True, keys, True)
    assert "SH_affected" in fields and "mature_sessions_2_to_5" in fields
    assert "SH_friday" in denominators.labels("20141128", "SH", None, True, keys, True)
    assert "SH_weekday" in denominators.labels("20141208", "SH", None, True, keys, False)
