"""Stock class arithmetic and the open sides of placement tables."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_control_next_balances as shares


def placement():
    return [["", "\u672c\u6b21\u53d1\u884c\u524d", "", "", "\u672c\u6b21\u53d1\u884c\u540e", ""],
            ["x", "\u80a1\u4efd\u6570\u91cf(\u80a1)", "\u6bd4\u4f8b(%)", "\u672c\u6b21\u589e\u52a0", "\u80a1\u4efd\u6570\u91cf(\u80a1)", "\u6bd4\u4f8b(%)"],
            ["\u6709\u9650\u552e\u6761\u4ef6\u7684\u6d41\u901a\u80a1\u4efd", "50", "50", "100", "150", "75%"],
            ["\u65e0\u9650\u552e\u6761\u4ef6\u7684\u6d41\u901a\u80a1\u4efd", "50", "50", "-", "50", "25%"],
            ["\u80a1\u4efd\u603b\u989d", "100", "100", "100", "200", "100"]]


def distribution():
    return [["", "\u672c\u6b21\u53d8\u52a8\u524d", "", "\u589e\u51cf(+/-)", "\u672c\u6b21\u53d8\u52a8\u540e", ""],
            ["", "\u6570\u91cf(\u80a1)", "\u6bd4\u4f8b%", "\u516c\u79ef\u91d1\u8f6c\u589e\u80a1\u672c", "\u6570\u91cf(\u80a1)", "\u6bd4\u4f8b%"],
            ["\u4e00\u3001\u9650\u552e\u6d41\u901a\u80a1", "20", "20", "20", "40", "20"],
            ["\u5176\u4e2d:\u9ad8\u7ba1\u9501\u5b9a\u80a1", "20", "20", "20", "40", "20"],
            ["\u4e8c\u3001\u65e0\u9650\u552e\u6d41\u901a\u80a1", "80", "80", "80", "160", "80"],
            ["\u4e09\u3001\u603b\u80a1\u672c", "100", "100", "100", "200", "100"]]


def release():
    return [["\u80a1\u4efd\u7c7b\u578b", "\u672c\u6b21\u9650\u552e\u80a1\u4efd\u4e0a\u5e02\u6d41\u901a\u524d", "\u672c\u6b21\u53d8\u52a8\u589e\u51cf(+,-)(\u80a1)", "\u672c\u6b21\u9650\u552e\u80a1\u4efd\u4e0a\u5e02\u6d41\u901a\u540e"],
            ["", "\u80a1\u6570", "", "\u80a1\u6570"], ["\u4e00\u3001\u9650\u552e\u6d41\u901a\u80a1", "50", "", "40"],
            ["1\u9650\u552e\u80a1", "35", "-15", "20"], ["2\u9ad8\u7ba1\u9501\u5b9a\u80a1", "15", "+5", "20"],
            ["\u4e8c\u3001\u65e0\u9650\u552e\u6d41\u901a\u80a1", "50", "+10", "60"], ["\u4e09\u3001\u80a1\u4efd\u603b\u6570", "100", "", "100"]]


def test_three_different_roles():
    a, b = shares.issue(placement())
    assert a["open"] == b["open"] and b["issued"] > a["issued"]
    a, b = shares.allocation(distribution())
    assert b["open"] == 2*a["open"]
    a, b = shares.released(release())
    assert b["open"]-a["open"] == a["limited"]-b["limited"] == 10


@pytest.mark.parametrize("table,reader,i,j,bad", [
    (placement, shares.issue, 2, 3, "150"), (placement, shares.issue, 3, 3, "0"),
    (placement, shares.issue, 4, 5, "98"), (placement, shares.issue, 3, 0, "limited"),
    (distribution, shares.allocation, 3, 4, "38"), (distribution, shares.allocation, 2, 1, "40"),
    (distribution, shares.allocation, 5, 3, "99"), (release, shares.released, 4, 2, "5"),
    (release, shares.released, 2, 2, "0"), (release, shares.released, 3, 3, "25"),
    (release, shares.released, 0, 3, "unknown"), (release, shares.released, 6, 1, "90"),
])
def test_inconsistent_cells(table, reader, i, j, bad):
    data = table()
    data[i][j] = bad
    with pytest.raises(DataQualityError):
        reader(data)


def test_table_edges_apply_only_to_target_rows(monkeypatch):
    monkeypatch.setattr(shares, "panel", lambda *args: [[20, 30, 40, 50, 60], [100, 50]])
    edges = [(1, 101, 140, 109), (10, 99, 70, 100), (1, 10, 150, 11)]
    assert shares.ruled(edges, 0, 1, True)[0] == [10, 20, 30, 40, 50, 60, 70]
    with pytest.raises(DataQualityError):
        shares.ruled([], 0, 1, True)


def test_identity_requires_code_and_date():
    record = dict(code="002563", day="20150423", period=None, kind=["allocation"])
    head = "002563\u4ea4\u6613\u65e5\u4e3a2015\u5e744\u670830\u65e5"
    assert shares.identity(shares.ALLOCATION, record, head, "\u5355\u4f4d:\u80a1")
    for invalid in [head.replace("002563", "0025630"), head.replace("30", "29")]:
        with pytest.raises(DataQualityError):
            shares.identity(shares.ALLOCATION, record, invalid, "")
    with pytest.raises(DataQualityError):
        shares.identity(shares.ALLOCATION, record, head, "\u5355\u4f4d:\u4e07\u80a1")
