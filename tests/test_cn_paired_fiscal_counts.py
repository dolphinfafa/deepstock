"""Test interrupted class labels, dated amounts and issuer context."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_paired_fiscal_counts import ENGINES, claims, identity, reference, repair_label


def pages():
    p = [[""] * 10 for _ in range(19)]
    p[12][0:2] = ["1\u3001\u4eba\u6c11\u5e01\u666e\u901a", "500"]
    p[14][0], p[15][0] = "\u80a1", "2\u3001\u5883\u5185\u4e0a\u5e02\u7684\u5916\u8d44\u80a1"
    return [p, deepcopy(p)]


def test_repair_never_combines_digits():
    raw = pages()
    a, b = repair_label(raw)
    assert a == b and len(a) == 17 and a[12][:2] == ["1\u3001\u4eba\u6c11\u5e01\u666e\u901a\u80a1", "500"]
    assert raw[0][12][0] == "1\u3001\u4eba\u6c11\u5e01\u666e\u901a"


@pytest.mark.parametrize("row,col", [(13, 7), (14, 1), (12, 0), (15, 0)])
def test_reject_content_on_a_continuation(row, col):
    raw = pages()
    raw[1][row][col] = "7"
    with pytest.raises(DataQualityError):
        repair_label(raw)


def test_claims_carry_role_issuer_and_period():
    v = dict(issued=100, open=95, limited=5, account=20)
    tag = claims("1207919637", "601126", [v, v])
    assert tag["closing"]["account"] != tag["opening"]["account"]
    assert tag["opening"]["limited"] != reference("1207919637", "601127", "opening", "limited", 5)
    for k, wrong in [("account", 96), ("issued", 101), ("limited", True)]:
        with pytest.raises(DataQualityError):
            claims("1207919637", "601126", [v, dict(v, **{k: wrong})])


def test_unverified_unit_and_historical_period():
    n = "1207408953"
    doc = dict(period="20191231", code="601126", day="20200327")
    v = {k: ["601126,2019\u5e74\u5e74\u5ea6\u62a5\u544a"] + [""] * 39 + ["\u5355\u4f4d:\u80a1"] for k in ENGINES}
    item = ("finalpage/2020-03-27/"+n+".PDF", doc, {})
    assert all(identity(n, item, {"pages": v}).values())
    v[ENGINES[0]][-1] += "\u5355\u4f4d:\u4e07\u80a1"
    assert not identity(n, item, {"pages": v})["unit"]
    doc["period"] = "20201231"
    with pytest.raises(DataQualityError):
        identity(n, item, {"pages": v})
