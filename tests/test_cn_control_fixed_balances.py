"""Original interval evidence and OCR-free digit leads."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_control_fixed_balances import BITS, ENGINES, intervals, label, locate, occurrences


def test_single_path_per_integer():
    for n in (1, 10, 1024, (1 << BITS)-1):
        markers = intervals(n)
        assert len(set(markers)) == len(markers) == BITS+1
        assert markers[0] == label(0, n) and markers[-1] == label(BITS, 0)
        if n != 1:
            assert intervals(n)[1:] == intervals(n ^ 1)[1:]
        else:
            assert markers[0] != label(0, 0)


@pytest.mark.parametrize("n", [0, -1, True, 9.1, 1 << BITS])
def test_no_invalid_marker(n):
    with pytest.raises(DataQualityError):
        intervals(n)


def test_allow_layout_breaks_without_promoting_digit_collisions():
    a, b = ENGINES
    sample = {"pages": {a: ["12,345", "012345", "12 345"], b: ["12345", "0", "12 345"]}}
    assert locate(sample, {"x": "12345", "y": "49999"}) == {"x": [[1, 3, 3], [2, 1, 0], [3, 3, 3]]}
    assert occurrences("123456", "123456", "12345") == 1
