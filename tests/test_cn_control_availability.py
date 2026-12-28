"""Keep issuer, adviser and actually tradable shares distinct."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_control_availability import apply, body, columns, total


def table():
    return [["", "", "", "\u672c\u6b21\u89e3\u9664\u9650\u552e\u6570\u91cf(\u80a1)", "\u672c\u6b21\u5b9e\u9645\u53ef\u4e0a\u5e02\u6d41\u901a\u6570\u91cf(\u80a1)", ""]] + [
        ["", "", "30", "30", "20", ""] for _ in range(7)] + [["", "\u5408\u8ba1", "210", "210", "140", ""]]


def test_separate_columns_with_verified_sums():
    t = table()
    assert columns(t, "63645939") == (210, 140)
    primary = [r[:4]+[""] for r in t]
    assert columns(primary, "63645938") == (210, None)
    assert total(t, 4) == 140


@pytest.mark.parametrize("row,col,text", [(0, 4, ""), (2, 2, "31"), (4, 3, "29"), (7, 4, "2.0"),
                                           (8, 4, "141"), (8, 1, "wrong")])
def test_block_disagreement(row, col, text):
    t = table()
    t[row][col] = text
    with pytest.raises(DataQualityError):
        columns(t, "63645939")


def test_release_date_and_narrative_must_both_match():
    notice = "\u672c\u6b21\u9650\u552e\u80a1\u4efd\u53ef\u4e0a\u5e02\u6d41\u901a\u65f6\u95f4\u4e3a2014\u5e749\u670812\u65e5\u3002\u5b9e\u9645\u53ef\u4e0a\u5e02\u6d41\u901a\u6570\u91cf\u4e3a3,000\u80a1"
    assert body(notice, "1200219617", "20140912", 3000) == dict(days=1, code=False)
    for altered in (notice.replace("9\u6708", "8\u6708"), notice.replace("\u5b9e\u9645", ""),
                    notice+notice.replace("9\u6708", "10\u6708")):
        with pytest.raises(DataQualityError):
            body(altered, "1200219617", "20140912", 3000)


def test_no_issued_shares_created_by_release():
    data = dict(issued=11, open=7, limited=4)
    assert apply(data, 4) == dict(issued=11, open=11, limited=0)
    assert data["open"] == 7
    for n in (0, 5, 2.3, False):
        with pytest.raises(DataQualityError):
            apply(data, n)
