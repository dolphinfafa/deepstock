"""A nearby balance cannot replace a missing or prior observation."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_control_histories import LABELS, POSITIVE, ZERO, adjacent, extract, rates, runs


def raw(day, n, whole=20):
    return dict(day=day, status=LABELS[POSITIVE if n else ZERO],
                row=[day, n, whole, "valid" if n else "missing"])


def test_next_amount_does_not_skip_distinct_states():
    sample = [raw(str(i), n) for i, n in enumerate([5, 6, None, 7, 7, None, None, 8, 6])]
    assert adjacent(sample, 3) == {"before": ("1", 2, 1, 6), "after": ("7", 4, 2, 8)}
    assert adjacent(sample, 0) == {"after": ("1", 1, 0, 6)}
    assert adjacent(sample, 8) == {"before": ("7", 1, 0, 8)}
    with pytest.raises(DataQualityError):
        adjacent(sample, 5)


def test_ignore_changes_only_to_total():
    values = [raw("a", 7), raw("b", 7, 30), raw("c", 7, 22)]
    assert adjacent(values, 1) == {}
    assert runs(values) == [[LABELS[POSITIVE], "a", "c", 3]]
    assert runs([values[0], raw("b", None), values[2]])[1] == [LABELS[ZERO], "b", "b", 1]
    assert runs([]) == []


def test_finer_rate_and_edge():
    assert rates((1, 1), (1, 100), 2_000_000) == dict(first="edge", wide="edge", second="out")
    assert rates((1, 1), (1, 51), 2_000_000)["wide"] == "in"
    assert rates((1, 1), (1, 50), 2_000_000)["second"] == "in"
    with pytest.raises(DataQualityError):
        rates((1, 1), (0, 0), 1)


def test_inconsistent_sources():
    with pytest.raises(DataQualityError):
        extract("a", "x", None, None, POSITIVE, 0)
    row = dict(ts_code="x", trade_date="b")
    with pytest.raises(DataQualityError):
        extract("a", "x", row, row, POSITIVE, 0)
