"""Verify separate share class changes before using them in a rate test."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_control_final_balances as last


def distribution():
    return [["", "\u672c\u6b21\u53d8\u52a8\u524d", "", "\u589e\u51cf(+/-)", "\u672c\u6b21\u53d8\u52a8\u540e", ""],
            ["", "\u6570\u91cf(\u80a1)", "\u6bd4\u4f8b%", "\u516c\u79ef\u91d1\u8f6c\u589e\u80a1\u672c", "\u6570\u91cf(\u80a1)", "\u6bd4\u4f8b%"],
            ["\u4e00\u3001\u9650\u552e\u6d41\u901a\u80a1", "20", "20", "20", "40", "20"],
            ["\u4e8c\u3001\u65e0\u9650\u552e\u6d41\u901a\u80a1", "80", "80", "80", "160", "80"],
            ["\u4e09\u3001\u603b\u80a1\u672c", "100", "100", "100", "200", "100"]]


def issue():
    return [["", "\u672c\u6b21\u53d8\u52a8\u524d", "", "\u672c\u6b21\u53d8\u52a8", "\u672c\u6b21\u53d8\u52a8\u540e", ""],
            ["", "\u80a1\u4efd\u6570\u91cf(\u80a1)", "\u6bd4\u4f8b", "\u589e\u51cf", "\u80a1\u4efd\u6570\u91cf(\u80a1)", "\u6bd4\u4f8b"],
            ["\u4e00\u3001\u9650\u552e\u6d41\u901a\u80a1(\u6216\u975e\u6d41\u901a\u80a1)", "40", "20", "50", "90", "36"],
            ["\u4e8c\u3001\u65e0\u9650\u552e\u6d41\u901a\u80a1", "160", "80", "", "160", "64"],
            ["\u5408\u8ba1", "200", "100", "50", "250", "100"]]


def test_equal_distributions_and_restricted_issue():
    prior, post = last.movement([distribution(), distribution()], issue=False)
    initial, final = last.movement([issue(), issue()], issue=True)
    assert initial == post and final["open"] == post["open"] == 2*prior["open"]
    assert final["issued"] == 250
    data = {last.HALF: [prior, prior], last.ANNUAL: [prior, final], last.ALLOCATION: [prior, prior],
            last.BONUS: [prior, post], last.ISSUE: [initial, final]}
    assert [len(v[-1]) for v in last.carry(data)] == [3]*5


@pytest.mark.parametrize("table,i,j,wrong", [(distribution, 3, 3, "85"), (distribution, 0, 1, "x"),
                                           (issue, 3, 3, "-"), (issue, 4, 3, "10"), (issue, 2, 5, "50")])
def test_wrong_arithmetic_or_label(table, i, j, wrong):
    sample = table()
    sample[i][j] = wrong
    with pytest.raises(DataQualityError):
        last.movement([sample, deepcopy(sample)], issue=table == issue)


def test_effective_date_must_be_explicit():
    info = dict(code=last.CODE, day="20151021", period=None, kind=["option"])
    raw = "\u4ee3\u7801002563 \u4e0a\u5e02\u65e5\u671f\u4e3a2015\u5e7410\u670826\u65e5 2015\u5e747\u670829\u65e5"
    pages = {engine: [raw]*6 for engine in last.ENGINES}
    last.detail(last.ISSUE, info, pages)
    pages[last.ENGINES[0]][:] = [raw.replace("26", "27")]*6
    with pytest.raises(DataQualityError):
        last.detail(last.ISSUE, info, pages)
