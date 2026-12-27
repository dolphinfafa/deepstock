"""Keep gaps and partial native readings distinct from empty pages."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_paired_share_readings import VERSIONS
from scripts.cn_preceding_share_readings import review


def page(a, b):
    return dict(readers=VERSIONS, pages=dict(pdfium=a, pypdf=b), issues=dict(pdfium=[], pypdf=[]))


def test_local_disagreement_does_not_become_two_readers():
    result = review(page(["", "\u65e0\u9650\u552e\u6761\u4ef6\u80a1\u4efd", "\u603b\u80a1\u672c"], ["", "other", "\u603b\u80a1\u672c"]))
    assert result["identical"] == 1 and result["blank"] == 1
    assert "unrestricted" in result["pages"]["2"]["single"]
    assert not result["events"]["movement"]


def test_original_page_schedule_must_survive():
    with pytest.raises(DataQualityError):
        review(page(["first", "last"], ["first"]))
