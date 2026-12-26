"""Check control columns before comparing to any recorded amount."""
from dataclasses import replace

import pytest

from scripts.cn_issuer_coordinates import Word, SHARE, annual_cells, money_cell
from scripts.report_cn_annual_geometry import effect


def word(x, y, end, val):
    return Word(x, y, end, y + 8, val)


def sample():
    return [word(190, 620, 207, "2016"), word(210, 620, 219, "\u5e74"), word(269, 609, 298, "2015\u5e74"),
            word(62, 700, 161, "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0"), word(62, 716, 107, "\u5229\u6da6(\u5143)"),
            word(181, 701, 229, "-12,345,678.9"), word(225, 717, 229, "0"),
            word(243, 702, 289, "98,765,432.10"), word(62, 736, 161, "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664"),
            word(181, 734, 229, "99,111,222.33")]


def test_first_cell_stays_signed_without_searching_for_target():
    table = sample()
    result, = annual_cells(table, [], "2016")
    assert result["fen"] == -1234567890
    assert result["cell"] == [[181, 701, 229, 709], [225, 717, 229, 725]]
    assert not annual_cells(table, [], "2015")
    other = [replace(w, y=w.y - 610, bottom=w.bottom - 610) for w in table[3:]]
    assert not annual_cells(other, [], "2016")
    assert annual_cells(other, table[:3], "2016")[0]["adjacent"]


def test_misaligned_ambiguous_or_rounded_is_not_an_exact_cell():
    source = sample()
    for index, value in ((0, "2017"), (1, "\u6708"), (2, "2015\u5e74\u7b2c\u4e09\u5b63\u5ea6"), (4, "\u5229\u6da6(\u4e07\u5143)"), (4, "\u5229\u6da6"),
                         (3, "\u5f52\u5c5e\u4e8e\u5c11\u6570\u80a1\u4e1c\u7684\u51c0"), (3, SHARE + "(\u6263\u975e)"), (5, "-"), (6, "9%"),
                         (7, "\u767e\u5206\u6bd4")):
        bad = list(source)
        bad[index] = replace(bad[index], value=value)
        assert not annual_cells(bad, [], "2016")
    for stray in (word(179, 700, 181, "-"), word(178, 700, 181, "("), word(230, 700, 232, "%"),
                  word(250, 610, 278, "2015\u5e74"), word(149, 620, 160, "\u7b2c\u4e00\u5b63\u5ea6")):
        assert not annual_cells(source + [stray], [], "2016")


@pytest.mark.parametrize("a,b,value", [
    ("-9,876,", "345.67", -987634567), ("-1,001.", "09", -100109), ("1,001", ".00", 100100),
    ("10,000.0", "0", 1000000), ("-12,456.78", "90", None), ("-12,345.", "9", None),
    ("1000", "20.00", None), ("-", "500.00", None), ("2,10,", "010.30", None)])
def test_cell_continuations(a, b, value):
    first = word(175, 300, 230, a)
    second = word(200, 315, 230, b)
    assert money_cell([first, second]) == value
    assert money_cell([first, replace(second, right=233)]) is None
    assert money_cell([first, replace(second, y=325)]) is None


def test_rounded_evidence_cannot_upgrade_even_directly_identified_terms():
    parts = {k: dict(link="direct", path="file", shared=k != "annual") for k in ("interim", "current", "annual")}
    row = dict(detail=parts, code="000001", cut="20190430", columns=True, arithmetic=True)
    for grade, level in [("rounded", "insufficient_common_pages"), ("differs", "insufficient_common_pages"),
                         ("matches", "direct")]:
        files = {"file": dict(checks=[dict(grade=grade)])}
        assert effect([row], files)[0]["diagnostic"] == level
        assert not row["detail"]["annual"]["shared"]


def test_only_title_metadata_can_be_excluded_from_pdf_page_xml():
    from xml.etree.ElementTree import ParseError

    from deepstock.data.store import DataQualityError
    from scripts.cn_issuer_coordinates import page_tree

    head = b"<html><head><title>\x01</title></head>"
    section = b"<doc><page><word>test</word></page></doc>"
    tree = page_tree(head + section + b"</html>")
    assert any(w.text == "test" for w in tree.iter())
    with pytest.raises(ParseError):
        page_tree(head + section.replace(b"test", b"te\x01st"))
    with pytest.raises(DataQualityError):
        page_tree(head + section + section)
