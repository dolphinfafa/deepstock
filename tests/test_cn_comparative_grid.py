"""Independent column and arithmetic controls for the two dated issuer checks."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_comparative_bridge as bridge
from scripts import report_cn_comparative_grid as grid


def statements(consolidated=True):
    numbers = [["1,300.00", "-2,100.00", "3,800.00", "6,000.00"],
               ["2,800.00", "-3,300.00", "2,600.00", "4,000.00"],
               ["-1,500.00", "1,200.00", "1,200.00", "2,000.00"]]
    if not consolidated:
        numbers = [numbers[1], numbers[1], ["-"] * 4]
    return [[name, *row] for name, row in zip(grid.LABELS, numbers, strict=True)]


def test_company_dashes_and_consolidated_signed_balance_are_distinct():
    expect = [280000, -330000, 260000, 400000]
    assert grid.components(statements(), True) == grid.components(statements(False), False) == expect
    for solo in (False, True):
        with pytest.raises(DataQualityError):
            grid.components(statements(solo), not solo)


@pytest.mark.parametrize(("row", "column", "literal"), [
    (1, 0, "parent"), (2, 1, "1,500.00"), (0, 2, "-2,100.01"), (0, 3, "3,800.0"), (2, 4, "-"),
])
def test_do_not_repair_a_disagreement(row, column, literal):
    rows = statements()
    rows[row][column] = literal
    with pytest.raises(DataQualityError):
        grid.components(rows, True)


def test_summary_rejects_a_standalone_quarter_in_the_ytd_slot(monkeypatch):
    monkeypatch.setattr(grid, "axes", lambda p: p)
    columns = [250000, 100000, 300000, 200000]
    titles = ["", "\u62a5\u544a\u671f(7-9\u6708)", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b(1-9\u6708)", "\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)"]
    monkeypatch.setattr(grid, "together", lambda lines, i, bounds: lines[i])
    monkeypatch.setattr(grid, "interval", lambda lines, i: lines[i])
    amounts = [grid.SUMMARY, "3,000.00", "2,500.00", "50.00"]
    source = {"pdfium": {30: titles, 31: [""] * 4, 32: amounts},
              "pypdf": {27: "".join(titles), 28: "".join(amounts)}}
    grid.match_summary(source, columns)
    with pytest.raises(DataQualityError):
        grid.match_summary(source, [columns[2], columns[1], columns[0], columns[3]])
    amounts[-1] = "49.99"
    source["pypdf"][28] = "".join(amounts)
    with pytest.raises(DataQualityError):
        grid.match_summary(source, columns)


def test_bridge_retains_one_fen_and_does_not_rebuild_q4():
    assert bridge.balance([101, -23], [44, -22], [58, -1]) == [-1, 0]
    with pytest.raises(ValueError):
        bridge.balance([1], [0], [])
    result = bridge.chronology([-2, -9, 3, 6], 2, [-2, -11, -8], 3)
    assert result["cumulative_matches"] == [True, True, True, False] and not result["fourth_inferred"]
    for total, current, third in [(3, [-2, -11, -8], 3), (2, [-2, -11, -8], -3),
                                  (2, [-2, -11, -7], 3), (2, [-2, None, -8], 3)]:
        with pytest.raises(DataQualityError):
            bridge.chronology([-2, -9, 3, 6], total, current, third)


@pytest.mark.parametrize("literal", ["-865.41", "0.01", "10.01"])
def test_minor_allocations_keep_scale_only_on_the_minority_row(literal):
    assert bridge.signed(literal, minority=True) == int(literal.replace(".", ""))
    with pytest.raises(DataQualityError):
        bridge.signed(literal)


@pytest.mark.parametrize("literal", ["-", "--7.01", "7.1", "7.010", "7,50", "7.50%", "+7.50", "(7.50)"])
def test_do_not_coerce_missing_or_ambiguous_minority(literal):
    with pytest.raises(DataQualityError):
        bridge.signed(literal, minority=True)
