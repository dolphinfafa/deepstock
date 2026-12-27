"""Demand both printed amounts, closing ratios and independent sums before checking daily data."""
from copy import deepcopy

import pytest

from scripts.cn_paired_table_readings import integer, interpret, ratio


def sheet():
    def line(title, a, pct, change, b, end):
        return [title, a, pct, "", "", "", "", change, b, end]
    header = line("", "\u6570\u91cf", "\u6bd4\u4f8b", "", "\u6570\u91cf", "\u6bd4\u4f8b(%)")
    return [line("", "\u672c\u6b21\u53d8\u52a8\u524d", "", "", "\u672c\u6b21\u53d8\u52a8\u540e", ""), header,
            line("\u4e00\u3001\u6709\u9650\u552e\u6761\u4ef6\u80a1\u4efd", "30", "30%", "-10", "20", "20%"),
            line("\u4e8c\u3001\u65e0\u9650\u552e\u6761\u4ef6\u80a1\u4efd", "70", "70%", "10", "80", "80%"),
            line("1\u3001\u4eba\u6c11\u5e01\u666e\u901a\u80a1", "70", "70%", "10", "80", "80%"),
            line("\u4e09\u3001\u80a1\u4efd\u603b\u6570", "100", "100", "-", "100", "100")]


def test_both_ends_and_sign_of_change():
    data = sheet()
    status, (info, start, end) = interpret([data, deepcopy(data)])
    assert status == "read" and info["both_endpoints"]
    assert start["limited"] == 30 and end["open"] == 80
    assert info["movement"]["issued"] == "absent"


@pytest.mark.parametrize("n,k,term", [(2, 1, ""), (2, 2, "28.55%"), (2, 7, "+10"), (3, 8, "8,0"),
                                      (4, 9, "82%"), (5, 8, "101")])
def test_incomplete_counts_bad_ratios_or_changes_fail(n, k, term):
    data = sheet()
    data[n][k] = term
    assert not interpret([data, data])[1][0]["both_endpoints"]


def test_column_conflict_even_if_sum_still_agrees():
    data, other = sheet(), sheet()
    other[2][2] = "30.0%"
    assert interpret([data, other]) == ("disagreement", None)
    other[0][1] = "\u672c\u6b21\u53d8\u52a8\u540e"
    assert interpret([data, other]) == ("header", None)
    data.append(data[2])
    assert interpret([data, data]) == ("row", None)


def test_foreign_class_is_not_folded_into_domestic_shares():
    data = sheet()
    data[4][1:3] = ["60", "60%"]
    data[4][8:] = ["70", "70%"]
    data.insert(5, ["3\u3001\u5883\u5916\u4e0a\u5e02\u5916\u8d44\u80a1", "10", "10%", "", "", "", "", "0", "10", "10%"])
    _, (info, _, end) = interpret([data, data])
    assert info["both_endpoints"] and info["closing"]["other_classes"]
    assert end["open"] > end["domestic"]


def test_unit_integer_or_percentage_has_no_float_tolerance():
    assert integer("1,001") == 1001 and integer("1.000") is None and integer("013") is None
    assert ratio("33.3%", 1, 3) == "agrees"
    assert ratio("33.30%", 1, 3) == "different"
    assert ratio("\u2014", None, None) == "missing"
