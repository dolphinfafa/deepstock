"""Test both notice grammars, independent publication clocks and post-release warnings."""
import pytest

from deepstock.data.store import DataQualityError

from scripts.report_cn_control_pre_release import POSITIONS, number, rates, reading, readings


SAMPLE = "\u622a\u81f3\u672c\u516c\u544a\u53d1\u5e03\u4e4b\u65e5,\u516c\u53f8\u603b\u80a1\u672c\u4e3a67,000\u4e07\u80a1,\u5c1a\u672a\u89e3\u9664\u9650\u552e\u7684\u80a1\u4efd\u6570\u91cf\u4e3a60,000\u4e07\u80a1"


@pytest.mark.parametrize("s", ["0", "-1", "01", "3,21", "10,00,000", "1.0", "1\u4e07"])
def test_ambiguous_amount(s):
    with pytest.raises(DataQualityError):
        number(s)


@pytest.mark.parametrize("year,term", [("2014", "\u9996\u6b21\u516c\u5f00\u53d1\u884c\u524d\u5df2\u53d1\u884c\u80a1\u4efd\u9650\u552e\u7684"), ("2015", "\u672c\u6b21\u89e3\u9664\u9650\u552e\u7684\u80a1\u4efd")])
def test_announcement_on_both_dated_forms(year, term):
    page = SAMPLE+term+"\u6570\u91cf\u4e3a60000\u4e07\u80a1\u4e0a\u5e02\u6d41\u901a\u65e5\u671f\u4e3a"+year+"\u5e743\u670812\u65e5"
    assert reading(page, year+"0312") == dict(issued=670000000, prior=70000000, nominal=670000000)
    for broken in (page.replace("60000", "59000"), page+page, page.replace("67,000", "60,000"),
                   page.replace("12\u65e5", "13\u65e5")):
        with pytest.raises(DataQualityError):
            reading(broken, year+"0312")


def old(day, both):
    out = {}
    for k in ("first", "second", "wide"):
        accepted = {s: "later" for s, n in POSITIONS.items() if rates(*both, n)[k] != "out"}
        out[k] = dict(hits=accepted)
        if k != "first":
            out[k]["clock"] = "later" if accepted else "unresolved"
    return dict(day=day, details=out, different=True)


def test_new_clock_does_not_replace_old_or_assert_validity():
    both = ((700000, 10000), (700000, 1000000))
    for day, when, warn in [("20140307", "later", False), ("20140310", "same_day", False),
                            ("20140311", "earlier", False), ("20140312", "earlier", True)]:
        prior = old(day, both)
        item = readings(prior, both, POSITIONS["issued"])
        assert item["checks"]["second"]["old"] == "later"
        assert item["checks"]["second"]["revised"] == when
        assert item["pre_release_after_listing"] == warn
        assert item["current"] == ["issued"] and "old" not in item["checks"]["first"]


def test_intermediate_quantity_is_not_dated_in_march():
    n = POSITIONS["interim"]
    both = ((n, 1000000), (n, 100000000))
    prior = old("20140331", both)
    item = readings(prior, both, n)
    assert item["checks"]["second"]["references"] == {"interim": "later"}
    assert not item["pre_release_after_listing"]
    prior["details"]["second"]["hits"] = {}
    with pytest.raises(DataQualityError):
        readings(prior, both, n)
