"""Do not promote the earlier released quantity to an effective date or trading decision."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_preceding_share_releases import last_block, printed, schedule, stamp


def words():
    return ["\u9996\u6b21\u516c\u5f00\u53d1\u884c\u524d\u5df2\u53d1\u884c\u80a1\u4efd\u672c\u6b21\u89e3\u9664\u9650\u552e\u7684\u6570\u91cf\u4e3a1,000\u80a1,\u5360\u516c\u53f8\u80a1\u4efd\u603b\u6570\u768410.0%\u3002\u672c\u6b21\u89e3\u9664\u9650\u552e\u7684\u80a1\u4efd\u4e0a\u5e02\u6d41\u901a\u65e5\u671f\u4e3a2013\u5e742\u670818\u65e5",
            "\u8f6c\u589e\u540e\u516c\u53f8\u603b\u80a1\u672c\u589e\u81f310,000\u80a1,\u6709\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a1\u4e3a1,000\u80a1",
            "\u672c\u6b21\u89e3\u9664\u9650\u552e\u80a1\u4efd\u7684\u4e0a\u5e02\u6d41\u901a\u65e5\u671f\u4e3a2013\u5e742\u670818\u65e5\u672c\u6b21\u89e3\u9664\u9650\u552e\u80a1\u4efd\u7684\u6570\u91cf\u4e3a1,000\u80a1,\u5360\u516c\u53f8\u80a1\u4efd\u603b\u6570\u768410.0%"]


def test_notice_prior_and_implied_stay_separate():
    (old, new), amount = schedule(words())
    assert old["issued"] == new["issued"] and new["open"] == old["open"] + amount == 10000
    assert new["limited"] == 0
    assert stamp("62115627", "previous_open", 1) != stamp("62115627", "before_open", 1)


@pytest.mark.parametrize("i,old,new", [(0, "10.0%", "10.1%"), (1, "10,000", "12,000"),
                                      (2, "1,000", "1,001"), (2, "18\u65e5", "17\u65e5")])
def test_conflicting_public_terms_fail(i, old, new):
    data = words()
    data[i] = data[i].replace(old, new)
    with pytest.raises(DataQualityError):
        schedule(data)


def test_earlier_unrelated_table_does_not_split_notice_columns():
    horizontal = [(0, y, 140, y) for y in (10, 30, 50, 70, 90)]
    vertical = [(x, 10, x, 50) for x in (10, 30, 70, 100, 140)]
    grid = last_block(horizontal + vertical + [(5, 70, 5, 90)], 2)
    assert grid == [[10, 30, 70, 100, 140], [50, 30, 10]]


def test_signed_transfer_balances_both_classes_and_preserves_issued():
    data = [["\u80a1\u4efd\u7c7b\u522b", "\u53d8\u52a8\u524d(\u80a1)", "\u672c\u6b21\u53d8\u52a8(\u80a1)", "\u53d8\u52a8\u540e(\u80a1)"],
            ["\u4e00\u3001\u6709\u9650\u552e\u6761\u4ef6A\u80a1\u5408\u8ba1", "42", "-7", "35"], [""]*4, [""]*4, [""]*4,
            ["\u4e8c\u3001\u65e0\u9650\u552e\u6761\u4ef6A\u80a1\u5408\u8ba1", "8", "7", "15"], ["\u4e09\u3001\u603b\u80a1\u672c", "50", "0", "50"]]
    assert printed("62121114", [data, data])[1] == 7
    data[1][2] = "7"
    with pytest.raises(DataQualityError):
        printed("62121114", [data, data])
