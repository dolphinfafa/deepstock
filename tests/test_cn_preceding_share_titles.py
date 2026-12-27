"""Preserve conflicting filenames and rejected publication dates in the source inventory."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_preceding_share_titles import screen, support


def example(path, caption, status="dated", day="20190501"):
    return ["601127", path, caption, 1, 32, "issuer", day, status]


def test_holder_caption_requires_inspection_before_any_release_inference():
    path = "finalpage/2019-05-01/1234567890.PDF"
    other = "finalpage/2019-05-01/1234567891.PDF"
    chosen, refused = screen({path: example(path, "\u524d\u5341\u540d\u65e0\u9650\u552e\u6761\u4ef6\u80a1\u4e1c"), other: example(other, "\u80a1\u672c", "conflict")})
    assert support(chosen)["categories"]["release"] == 1
    assert not chosen[path]["same_day"] and refused[other]["status"] == "conflict"


def test_duplicate_names_and_overlap_with_original_period_fail():
    one = "finalpage/2019-05-01/1234567890.PDF"
    two = one.replace("05-01", "05-02")
    with pytest.raises(DataQualityError):
        screen({one: example(one, "\u4e0a\u5e02\u6d41\u901a"), two: example(two, "\u4e0a\u5e02\u6d41\u901a", day="20190502")})
    with pytest.raises(DataQualityError):
        screen({one: example(one, "\u4e0a\u5e02\u6d41\u901a", day="20200625")})
