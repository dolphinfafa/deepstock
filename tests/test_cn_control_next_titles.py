"""The same notice may have more than one category."""
import pytest

from deepstock.data.store import DataQualityError

from scripts.cn_control_next_titles import detail


def document(title, when="20150430", size=32, status="dated"):
    return ["002563", "finalpage/2015-04-30/123.pdf", title, 0, size, "o", when, status]


def test_release_and_allocation_are_independent():
    doc = detail(document("\u9650\u552e\u80a1\u4e0a\u5e02\u6d41\u901a\u53ca\u6743\u76ca\u5206\u6d3e"))
    assert doc["same_day"] and {"release", "allocation"} <= set(doc["kind"])
    assert detail(document("ordinary")) is None


@pytest.mark.parametrize("kwargs", [dict(when="20150429"), dict(when="20150501"), dict(size=0), dict(status="script")])
def test_invalid_public_notice(kwargs):
    with pytest.raises(DataQualityError):
        detail(document("\u9650\u552e", **kwargs))
