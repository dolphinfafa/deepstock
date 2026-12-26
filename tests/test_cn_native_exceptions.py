"""A repeated amount in another row cannot substitute for the visually checked position."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_issuer_coordinates import Word
from scripts.report_cn_native_exceptions import at


def test_exact_top_left_retains_sign_and_adjacent_controls():
    x = Word(14, 22, 70, 33, "-3,451.00")
    y = Word(14, 42, 70, 53, "3,451.00")
    assert at([x, y], 14, 22, -345100) == x.box()
    with pytest.raises(DataQualityError):
        at([x, y], 14, 42, -345100)
    with pytest.raises(DataQualityError):
        at([x, y], 14, 21, -345100)
    with pytest.raises(DataQualityError):
        at([x, x], 14, 22, -345100)
