import pytest

from deepstock.data.store import DataQualityError

from scripts import report_sec_periodic_annual_repeats as rep


def test_do_not_join_intervening_risk_items():
    text = "Lead\nItem 1A. Risk Factors\nParagraph one\nItem 1A. Risk Factors (continued)\nParagraph two\nItem 1B. Unresolved Staff Comments"
    a, b = rep.spans(text)
    assert a["reason"] == "another_start" and a["stop"] == b["start"] and a["words"] == 2
    assert b["next"] == "1b" and b["reason"] == "end"
    assert len(rep.spans("Item 1A. Risk Factors\nParagraph two\nOther")) == 1


def test_different_part_is_not_a_close():
    r, = rep.spans("Lead\nItem 1A. Risk Factors\nDetails\nPart II. Item 2. Properties")
    assert r["reason"] == "different_part"


@pytest.mark.parametrize("suffix,marker", [("", False), ("(continued)", True), ("(cont'd)", True),
                                          ("section", False), ("continued wording", False)])
def test_unmodified_tail(suffix, marker):
    prefix, title = "TableOfContents", "Item1A.RiskFactors"
    data = prefix+title+suffix
    record = rep.block_observation(data, [0, len(prefix), len(data)], len(prefix), len(prefix+title))
    assert record["continued"] == marker and record["contents_before"] and record["empty"] == (not suffix)


def test_independent_end_fragments():
    text = "Entry"+"Item1B.UnresolvedStaffComments"
    result = rep.end_links(text, {"ok": [5], "dup": [5, 5]},
                           [(0, 3, "ok", "Unresolved Staff Comments"), (0, 3, "dup", "Unresolved Staff Comments")],
                           5, 4)
    assert result == [dict(item="1b", offset=0, heading=True, agrees=True)]


def test_only_the_original_ambiguous_reports():
    with pytest.raises(DataQualityError):
        rep.inspect_one("", "", {"risk": {"status": "long"}})
