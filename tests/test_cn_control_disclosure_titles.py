"""Calendar control, identity and extra search terms."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_control_disclosure_titles import detail


def record(text, path="finalpage/2014-05-15/123.pdf", status="dated"):
    return ["002564", path, text, None, 20, "org", "20140515", status]


@pytest.mark.parametrize("word,tag", [("\u5173\u4e8e\u8463\u4e8b\u8f9e\u804c\u7684\u516c\u544a", "officer"), ("\u9501\u5b9a\u671f", "locked"),
                                      ("\u6743\u76ca\u53d8\u52a8", "holder"), ("\u505c\u724c\u516c\u544a", "trading")])
def test_expanded_selection(word, tag):
    doc = detail(record(word))
    assert doc["day"] == "20140515" and doc["supplement"] == [tag]
    assert word not in str(doc) and not doc["same_day"]


def test_metadata_does_not_become_a_document():
    assert detail(record("\u51cf\u6301", "metadata.js", "metadata")) is None
    assert detail(record("\u5176\u4ed6\u901a\u77e5")) is None
    for row in (record("\u51cf\u6301", "a.js"), record("\u505c\u724c\u516c\u544a", "finalpage/2014-05-14/123.pdf"),
                record("other", "metadata.js", "unknown"), ["other", *record("other")[1:]]):
        with pytest.raises(DataQualityError):
            detail(row)
