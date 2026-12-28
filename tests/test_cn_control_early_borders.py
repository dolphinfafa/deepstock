"""Verify positioned digits independently of merged text cells."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_control_early_borders as early


def font():
    return {"/Widths": [500]*32, "/FirstChar": 32, "/Subtype": "/TrueType", "/Encoding": "/WinAnsiEncoding"}


def test_letter_and_word_spacing():
    values = early.placement([b"1 ", 100, b"2"], font(), [10, 0, 0, 10, 4, 0], .1, .2)
    assert values == [(4, "1"), (17, "2")]


@pytest.mark.parametrize("key,value", [("/Encoding", "other"), ("/ToUnicode", True), ("/Widths", [0]*32)])
def test_no_silent_font_repair(key, value):
    with pytest.raises(DataQualityError):
        early.placement([b"1"], {**font(), key: value}, [1, 0, 0, 1, 0, 0], 0, 0)


def test_only_reposition_when_digits_exhaust_the_suffix():
    legacy = [["h"]]*2 + [["open1", "23"]+[""]*8 for _ in range(16)]
    target = [[], []] + [["", "12", "3"]+[""]*7 for _ in range(16)]
    table = early.separate(legacy, target)
    assert table[-1][:3] == ["open", "12", "3"]
    target[-1][2] = "4"
    with pytest.raises(DataQualityError):
        early.separate(legacy, target)


def test_issuer_on_its_own_line():
    label = "\u80a1\u7968\u4ee3\u7801: 002357"
    assert early.COVER.search(label+"\n2")
    assert not early.COVER.search(label+"2")
