"""Keep date-specific narratives separate from subsequent account growth."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_paired_treasury_timing import FISCALS, compare, disclosure, quantity


def dataset():
    a, b, c = FISCALS
    amounts = {a: dict(initial=1000), b: dict(may=400, change=400, first_two=1400, later=1500),
               c: dict(may=400, year=1700, in_year=300, later=1800, later_round=400),
               "1206277638": dict(initial=1000, may=400, first_two=1400),
               "1206337539": dict(total=3000, excluded=1400, paid=1600), "1206351783": dict(first_two=1400),
               "1206375348": dict(first_two=1400), "1206375351": dict(may=400),
               "1207217866": dict(first_two=1400, in_year=300, year=1700)}

    def record(n):
        return dict(issued=3000, limited=n, open=3000-n)
    fiscal = {a: [record(0), record(1000)], b: [record(1000), record(1400)], c: [record(1000), record(1700)]}
    return amounts, fiscal, dict(record(0), account=1400), dict(record(0), account=2100)


def test_no_backdating_of_a_final_account():
    args = dataset()
    assert all(compare(*args).values())
    changed = deepcopy(args)
    changed[1][FISCALS[2]][1]["limited"] = changed[-1]["account"]
    assert not compare(*changed)["year"]
    assert compare(*changed)["initial"]


def test_may_proposal_and_excluded_custody_are_two_checks():
    args = dataset()
    args[0]["1206375348"]["first_two"] += 1
    result = compare(*args)
    assert not result["first_two"] and result["excluded"] and result["paid"]


def test_two_periods_are_disjoint():
    line = "\u622a\u81f32019\u5e7412\u670831\u65e5,\u516c\u53f8\u672c\u6b21\u5df2\u7d2f\u8ba1\u56de\u8d2d\u80a1\u4efd\u6570\u91cf\u4e3a2,000\u80a1"
    second = "\u622a\u81f32019\u5e745\u670815\u65e5,\u516c\u53f8\u524d\u4e24\u6b21\u5df2\u56de\u8d2d\u80a1\u4efd\u6570\u91cf\u4e3a9,000\u80a1\u3002\u622a\u6b622019\u5e7412\u670831\u65e5,\u4e09\u6b21\u56de\u8d2d\u80a1\u4efd\u7684\u6570\u91cf\u7d2f\u8ba1\u4e3a11,000\u80a1"
    assert disclosure("1207217866", [line, second]) == dict(in_year=2000, year=11000, first_two=9000)
    with pytest.raises(DataQualityError):
        disclosure("1207217866", [line, second.replace("2019", "2020")])
    with pytest.raises(DataQualityError):
        quantity(line+line, "\u7d2f\u8ba1\u56de\u8d2d\u80a1\u4efd\u6570\u91cf\u4e3a")


def test_subtraction_must_reconcile():
    words = "\u516c\u53f8\u4ee52018\u5e74\u672b\u603b\u80a1\u672c5,000\u80a1\u6263\u51cf\u4e0d\u53c2\u4e0e\u5229\u6da6\u5206\u914d\u7684\u56de\u8d2d\u80a1\u4efd1,000\u80a1,\u53734,000\u80a1\u4e3a\u57fa\u6570"
    assert disclosure("1206337539", [words, "\u56de\u8d2d\u4e13\u7528\u8bc1\u5238\u8d26\u6237"])["paid"] == 4000
    with pytest.raises(DataQualityError):
        disclosure("1206337539", [words.replace("4,000", "2,000"), "\u56de\u8d2d\u4e13\u7528\u8bc1\u5238\u8d26\u6237"])
