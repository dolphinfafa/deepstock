"""Never confuse a rounded visible lead with a captured original."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_control_change_register as history


def test_exact_decomposition_and_endpoints():
    for a, b in [(5, 5), (7, 15), (6, 33)]:
        blocks = history.range_labels(a, b)
        for k in range(1, 36):
            assert len(set(blocks).intersection(history.intervals(k))) == int(a <= k <= b)
    with pytest.raises(DataQualityError):
        history.range_labels(5, 4)


def test_preview_requires_exact_units_order_and_classes():
    rows = [[history.datetime.strptime(k, "%Y%m%d").date().isoformat(), "\u9650\u552e\u80a1\u4efd\u4e0a\u5e02",
             "3.00\u4ebf", "2.00\u4ebf", "1.00\u4ebf"] for k in history.DAYS]
    assert not history.lead(rows)["original_receipt"]
    assert len(history.table(rows)) == 7
    with pytest.raises(DataQualityError):
        history.table(rows[::-1])
    rows[0][-1] = "1.01\u4ebf"
    with pytest.raises(DataQualityError):
        history.table(rows)
    with pytest.raises(DataQualityError):
        history.amount("2.00\u4e07\u80a1")
