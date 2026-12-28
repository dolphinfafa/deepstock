"""Require two original quantity columns, markers, subtotals and percentages."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_control_issuer_balances import PAYOUT, distribution, reference


def example():
    return [["", "\u672c\u6b21\u53d8\u52a8\u524d", "", "\u672c\u6b21\u53d8\u52a8\u589e\u51cf(+,-)", "\u672c\u6b21\u53d8\u52a8\u540e", ""],
            ["", "\u6570\u91cf", "\u6bd4\u4f8b%", "\u9001\u80a1", "\u6570\u91cf", "\u6bd4\u4f8b%"],
            ["\u4e00\u3001\u6709\u9650\u552e\u6761\u4ef6\u80a1\u4efd", "30", "30%", "3", "33", "30%"],
            ["\u4e8c\u3001\u65e0\u9650\u552e\u6761\u4ef6\u80a1\u4efd", "70", "70%", "7", "77", "70%"],
            ["\u4e09\u3001\u80a1\u4efd\u603b\u6570", "100", "100", "10", "110", "100"]]


def test_split_header_and_aligned_columns():
    a = example()
    b = deepcopy(a)
    b[0][1:3] = ["\u672c\u6b21\u53d8\u52a8", "\u524d"]
    assert distribution((a, b)) == [dict(open=70, limited=30, issued=100), dict(open=77, limited=33, issued=110)]
    b[2][4] = "32"
    with pytest.raises(DataQualityError):
        distribution((a, b))


@pytest.mark.parametrize("row,col,text", [(0, 1, ""), (1, 3, ""), (2, 0, "wrong"), (2, 4, "33.0"),
                                           (3, 2, "75%"), (3, 3, "6"), (4, 1, "0"), (4, 4, "111")])
def test_both_readers_can_agree_on_a_bad_table(row, col, text):
    table = example()
    table[row][col] = text
    with pytest.raises(DataQualityError):
        distribution([table, table])


def test_reference_binds_side_class_and_number():
    a = reference(PAYOUT, "opening", "open", 8)
    assert len({a, reference(PAYOUT, "closing", "open", 8), reference(PAYOUT, "opening", "limited", 8),
                reference("63868852", "opening", "open", 8)}) == 4
    for n in (-1, 1.2, False):
        with pytest.raises(DataQualityError):
            reference(PAYOUT, "opening", "open", n)
