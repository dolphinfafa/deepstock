"""A later quarter can describe a previous change without making the first plan contemporaneous proof."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_paired_action_tables import date_term, delta, parse


def table():
    return [["\u80a1\u4efd\u7c7b\u522b", "\u53d8\u52a8\u524d(2020\u5e743\u670831\u65e5)", "\u53d1\u884c\u80a1\u4efd", "\u672c\u6b21\u53ef\u8f6c\u503a\u8f6c\u80a1", "\u53d8\u52a8\u540e(2020\u5e746\u670830\u65e5)"],
            ["\u6709\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a1", "20", "10", "0", "30"],
            ["\u65e0\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a1", "80", "0", "5", "85"],
            ["\u603b\u80a1\u672c", "100", "\u2014", "\u2014", "115"]]


def test_dashes_do_not_become_explicit_totals():
    doc = table()
    stats, ends, diff = parse([doc, doc], "second")
    assert stats["consistent"] and stats["total_checked"] and not stats["total_given"]
    assert stats["dates"] == ["20200331", "20200630"] and ends[1]["issued"] == 115
    assert "issued" not in diff
    assert date_term("20200930") == "2020\u5e749\u670830\u65e5" and delta("-12,010") == -12010


def test_change_must_also_match_its_class():
    doc = table()
    doc[1][2], doc[2][2] = "9", "1"
    info = parse([doc, doc], "second")[0]
    assert not info["consistent"] and info["total_checked"]


def test_wrong_period_and_disagreeing_cells_refused():
    doc, other = table(), deepcopy(table())
    other[0][-1] = "\u53d8\u52a8\u540e(2020\u5e749\u670830\u65e5)"
    with pytest.raises(DataQualityError):
        parse([doc, other], "second")
    with pytest.raises(DataQualityError):
        parse([other, other], "second")
    with pytest.raises(DataQualityError):
        parse([doc, doc], "third")


def test_undated_before_and_after_columns_do_not_date_an_unlock():
    doc = [["\u7c7b\u522b", "\u672c\u6b21\u53d8\u52a8\u524d", "\u672c\u6b21\u53d8\u52a8\u6570", "\u672c\u6b21\u53d8\u52a8\u540e"],
           ["\u65e0\u9650\u552e\u6761\u4ef6\u80a1\u4efd", "35", "+10", "45"],
           ["\u6709\u9650\u552e\u6761\u4ef6\u80a1\u4efd", "15", "-10", "5"], ["\u603b\u8ba1", "50", "0", "50"]]
    result, _, _ = parse([doc, doc], "unlock")
    assert result["consistent"] and not result["dates"]
    doc[2][-1] = ""
    with pytest.raises(DataQualityError):
        parse([doc, doc], "unlock")
