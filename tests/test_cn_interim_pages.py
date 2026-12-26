"""Verify page selection without requiring the target value."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_interim_pages import pages_for, parent_hint, physical, scope


def test_form_feed_is_not_a_page_and_interior_blank_is_preserved():
    assert physical(["a", "", "b", ""]) == ["a", "", "b"]
    for pages in ([], [""], ["a", "b"]):
        with pytest.raises(DataQualityError):
            physical(pages)


def test_prior_pages_are_kept_and_a_new_one_needs_labels_not_amounts():
    raw = ["\u5408\u5e76\u5229\u6da6\u8868\n\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6", "", "1,234,567.89", "", "2018 \u5e74 1-9 \u6708"]
    layout = ["", "\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e\n\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\n\u5229\u6da6", "", "\u6bcf\u80a1\u6536\u76ca", ""]
    earlier = dict(pages=6, locations=[[5]])
    a = pages_for(layout, raw, earlier, amount(123456789))
    b = pages_for(layout, raw, earlier, amount(-123456789))
    assert a["selected"] == b["selected"] == [1, 2, 5]
    assert a["raw"] == [[3, [1]]] and not b["raw"]
    assert not parent_hint("\u5f52\u5c5e\u4e8e\u5c11\u6570\u80a1\u4e1c\u7684\u7efc\u5408\u6536\u76ca\u603b\u989d")
    assert not parent_hint("\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u51c0\u5229\u6da6")
    with pytest.raises(DataQualityError):
        pages_for(layout, raw[:-1], earlier, "missing")
    with pytest.raises(DataQualityError):
        pages_for(layout, raw, dict(earlier, locations=[[6]]), "missing")


def test_changed_release_scope_fails_closed():
    with pytest.raises(DataQualityError):
        scope([])
