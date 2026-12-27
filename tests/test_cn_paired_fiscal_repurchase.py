"""Separate account ownership from legal classification."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_paired_fiscal_repurchase import ENGINES, STRUCTURE, evidence, read


def table():
    t = [["", "\u672c\u6b21", "\u56de\u8d2d\u524d", "\u672c\u6b21\u56de\u8d2d\u540e", ""],
         ["\u80a1\u4efd\u7c7b\u522b", "\u80a1\u4efd\u6570\u91cf(\u80a1)", "\u5360\u603b\u80a1\u672c\u7684\u6bd4\u4f8b", "\u80a1\u4efd\u6570\u91cf(\u80a1)", "\u5360\u603b\u80a1\u672c\u7684\u6bd4\u4f8b"],
         ["\u6709\u9650\u552e\u80a1\u4efd", "0", "0%", "0", "0%"],
         ["\u65e0\u9650\u552e\u80a1\u4efd", "100000", "100%", "100000", "100%"],
         ["\u5176\u4e2d:\u56de\u8d2d\u4e13\u7528\u8bc1\u5238\u8d26\u6237", "10000", "10%", "30000", "30%"],
         ["\u80a1\u4efd\u603b\u6570", "100000", "100%", "100000", "100%"]]
    other = deepcopy(t)
    other[0][1:3] = ["\u672c\u6b21\u56de\u8d2d\u524d", ""]
    return t, other


def test_only_the_account_moves():
    text = ["601126 \u56de\u8d2d\u5b9e\u65bd\u7ed3\u679c", "2019\u5e747\u67089\u65e5,\u516c\u53f8\u9996\u6b21\u5b9e\u65bd\u56de\u8d2d\u80a1\u4efd\u3002"
            "2020\u5e746\u670810\u65e5,\u516c\u53f8\u5b8c\u6210\u4e86\u672c\u6b21\u80a1\u4efd\u56de\u8d2d\u3002\u672c\u6b21\u56de\u8d2d\u516c\u53f8\u80a1\u4efd20,000\u80a1", STRUCTURE]
    data = {"pages": {k: text[:] for k in ENGINES}}
    before, after = evidence(data, table())
    assert after["account"]-before["account"] == 20000
    assert before["open"] == after["issued"] == after["open"]
    data["pages"][ENGINES[1]][1] = text[1].replace("20,000", "30,000")
    with pytest.raises(DataQualityError):
        evidence(data, table())


@pytest.mark.parametrize("i,j,new", [(0, 1, ""), (1, 4, "N"), (2, 1, ""), (3, 1, "0"), (4, 4, "31%"),
                                      (4, 3, "8000"), (5, 0, "")])
def test_disagreements_and_shared_errors(i, j, new):
    pair = table()
    pair[1][i][j] = new
    with pytest.raises(DataQualityError):
        read(pair)
    with pytest.raises(DataQualityError):
        read([pair[1], pair[1]])
