"""Only the selected physical rules bound the row."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_paired_fiscal_borders import continuity, counts, panel


def test_active_edges_intersect_interior_and_cluster_nearby_rules():
    bounds = [[0, y, 100, y] for y in (10, 30, 50, 70)]
    bounds += [[x, 8, x, 52] for x in (0, 48, 49, 100)] + [[25, 60, 25, 75], [30, 49, 30, 62]]
    assert panel(bounds, 1, 3) == [[0, 48.5, 100], [50, 30, 10]]
    with pytest.raises(DataQualityError):
        panel(bounds, 1, 4)


@pytest.mark.parametrize("edge", [[0], [0, 9, 25], [0, 12]])
def test_interrupted_columns_cannot_be_silently_moved(edge):
    continuity([0, 10], [0, 11])
    with pytest.raises(DataQualityError):
        continuity([0, 10], edge)


def test_identical_rows_are_counted_once_per_page():
    d = {"pages": [{"common": 1}, {"common": 1}], "rows": 3}
    assert counts({"records": {"a": d}}) == dict(files=1, split=1, rows=3, identical=2, pages=2)
