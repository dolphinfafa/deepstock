"""Synthetic exact-phrase controls for corporate introductions."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_primary_introductions import ORDERS, READERS, agreement, introduction, observation, pin

NAME = "\u7532\u4e59\u80a1\u4efd\u6709\u9650\u516c\u53f8"
PERIOD = "20140930"
TITLE = "2014\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u5168\u6587"


def test_label_board_and_fiscal_running_header_are_different_sources():
    for line, role in [(NAME, "standalone"), ("\u7f16\u5236\u5355\u4f4d\uff1a" + NAME, "preparer"),
                       (NAME + "\u8463\u4e8b\u4f1a", "board"), ("\u516c\u53f8\u4e2d\u6587\u540d\u79f0\uff1a" + NAME, "corporate"),
                       (NAME + TITLE, "title")]:
        item = observation(line, 1, 2, PERIOD)
        assert item["name"] == pin(NAME) and item["role"] == role
    assert observation(NAME + TITLE, 2, 1, PERIOD)["role"] == "running"
    assert observation(NAME + TITLE, 3, 5, PERIOD) is None
    assert observation(NAME + TITLE, 2, 1, "20130930") is None


def test_no_borrowed_suffix_or_truncated_company():
    for invalid in ("1" + NAME, NAME + "\u5b50\u516c\u53f8", NAME + "\u661f\u8fb0\u80a1\u4efd\u6709\u9650\u516c\u53f8",
                    "\u7532\u80a1\u4efd\u6709\u9650\u516c\u53f8", "\u5b50\u516c\u53f8" + NAME, "\u5173\u4e8e" + NAME, "\u7f16\u5236\u5355\u4f4d\uff1a" + NAME + "\u7cfb\u5408\u5e76\u8303\u56f4"):
        assert observation(invalid, 1, 1, PERIOD) is None
    assert observation("\u4e19\u4e01" + NAME, 1, 1, PERIOD)["name"] != pin(NAME)
    assert observation(NAME, 4, 1, PERIOD) is None


def test_running_header_requires_more_than_one_page():
    assert not introduction([TITLE, NAME+TITLE+"\n"+NAME+TITLE], "000123", PERIOD)["supported"]
    assert introduction([TITLE, NAME+TITLE, NAME+TITLE], "000123", PERIOD)["supported"] == [pin(NAME)]
    with pytest.raises(DataQualityError):
        introduction([TITLE]*11, "000123", PERIOD)


def test_one_engine_twice_is_not_an_independent_confirmation():
    page = NAME + "\n" + TITLE + "\n\u80a1\u7968\u4ee3\u7801\uff1a000123"
    views = {k: introduction([page], "000123", PERIOD) for k in READERS + ORDERS}
    def result():
        return agreement(views, None, None, "unmarked", False)["result"]

    assert result() == "direct"
    assert agreement(views, None, None, "cancelled", False)["result"] == "marked"
    assert agreement(views, None, "different", "unmarked", False)["result"] == "name_disagreement"
    assert agreement(views, None, None, "unmarked", True)["result"] == "reader"
    for k in READERS:
        views[k] = introduction([TITLE], "000123", PERIOD)
    assert result() == "insufficient"
    views["pdfium"] = introduction([NAME+"\n"+TITLE], "000123", PERIOD)
    assert result() == "name_only"


def test_another_code_name_or_period_vetoes_a_positive_caption():
    page = NAME + "\n" + TITLE + "\n\u80a1\u7968\u4ee3\u7801\uff1a000123"
    views = {k: introduction([page], "000123", PERIOD) for k in READERS + ORDERS}
    for different, result in [(page.replace("000123", "000124"), "other_code"),
                              (page.replace("\u7532\u4e59", "\u4e19\u4e01"), "competing_name"),
                              (page.replace("2014", "2013"), "competing_caption")]:
        views["pypdf"] = introduction([different], "000123", PERIOD)
        assert agreement(views, None, None, "unmarked", False)["result"] == result
