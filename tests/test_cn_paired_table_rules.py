"""Reconstruct cells only from visible rules and the local coordinate grid."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_paired_table_rules import cells, centers, mesh


def test_stacked_edges_cannot_chain_across_gaps():
    assert centers([1, 2, 3, 4, 5]) == [2, 4.5]
    assert centers([]) == []


def test_thin_paths_and_non_overlapping_cells():
    grid = mesh([(1, 10, 1, 40), (30, 10, 30, 40), (60, 10, 60, 40), (1, 10, 60, 10),
                 (1, 25, 60, 25), (1, 40, 60, 40), (5, 20, 8, 28), (2, 30, 7, 30)])
    assert grid == [[1, 30, 60], [40, 25, 10]]
    pts = [(3, 30, "12"), (5, 30, "3"), (30, 30, "5"), (2, 12, "n"), (7, 18, "y"),
           (62, 12, "note"), (1, 0, "caption")]
    assert cells(pts, grid) == [["123", "5"], ["yn", ""]]


@pytest.mark.parametrize("grid", [([3, 3], [2, 1]), ([5, 7], [2, 5])])
def test_inverted_or_degenerate_cells_rejected(grid):
    with pytest.raises(DataQualityError):
        cells([], grid)
