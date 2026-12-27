"""Keep target-based OCR, consecutive digits and independent physical roles separate."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_scan_columns import PARENT, SHARE, amount, conclusion, header_cells, placement, read_number


def test_damaged_or_detached_signs_are_not_repaired():
    for token in ["- 1,100.00", "1,100.00%", "1,100.0", "(1,100.00)", "| -1,100.00",
                  "1, 100.00", "11,00.00", "1,100.00 1,100.00", "SOS", "1,10O.00", "+1,100.00"]:
        assert read_number(token)["token"] is None


def test_consistent_spacing_does_not_produce_contiguous_reading():
    a, b = read_number("-11,550,120.01\n"), read_number("-11, 550, 120. 01\n")
    assert a["token"] == b["token"] == amount(-1155012001)
    assert a["form"] == "plain" and b["form"] == "spaced" and a["negative"] and b["negative"]


def test_unverified_neighbor_is_not_current():
    pair = [dict(spec=dict(dpi=dpi), reads=[dict(text=v) for v in row])
            for dpi, row in [(275, ("\u672c\u671f\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d")), (400, ("\u4e0a\u671f\u91d1\u989d", "\u672c\u671f\u91d1\u989d"))]]
    assert header_cells(pair, "\u672c\u671f\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d") == [[True, True], [False, False]]
    with pytest.raises(DataQualityError):
        header_cells(pair[:1], "\u672c\u671f\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d")


def test_equal_digit_control_is_not_an_ownership_line():
    band = (7, 71, 100, 180, 400, 1500, 650)
    clips = [dict(spec=dict(dpi=v), reads=dict(label=dict(text="\u6309\u4e2d\u56fd\u4f1a\u8ba1\u51c6\u5219"),
                 number=dict(text="-1,400.07"), context=dict(text=""))) for v in (275, 400)]
    row = dict(clips=clips, hit=dict(page=7, line=71, flags=[], token=amount(-140007)))
    test = placement("63013640", row, band)
    assert test["role"] == "control" and test["paired"] and not test["any_owner"]
    row["clips"][0]["reads"]["number"]["text"] = "1,400.07"
    with pytest.raises(DataQualityError):
        placement("63013640", row, band)


def test_link_requires_both_distinct_roles_and_preserves_the_prior_evidence_limit():
    observations = [dict(role=r, paired=True, spaced=False, token="test", flags=[], any_owner=True)
                    for r in ("summary", "statement")]
    columns = dict(summary=[[True, True]], statement=[[True, True]], repeat=[],
                   whole=[dict(title=True, statement=True, unit=True)])
    value = conclusion(observations, columns)
    assert value["linked"] and value["searched"] and not value["comparable"]
    for patch in (dict(paired=False), dict(flags=["overlap"]), dict(any_owner=False)):
        assert not conclusion([observations[0], {**observations[1], **patch}], columns)["linked"]
    assert not conclusion(observations, {**columns, "statement": [], "repeat": [[True, True]]})["linked"]
    with pytest.raises(DataQualityError):
        conclusion(observations[:1]*2, columns)


def test_statement_caption_must_be_exact_not_a_prefix_only():
    band = (72, 40, 100, 180, 400, 1500, 650)
    clips = [dict(spec=dict(dpi=v), reads=dict(label=dict(text=PARENT+"\u8c03\u6574"),
                 number=dict(text="1,211.00"), context=dict(text=SHARE))) for v in (275, 400)]
    row = dict(clips=clips, hit=dict(page=72, line=40, flags=[], token=amount(121100)))
    assert not placement("63013640", row, band)["any_owner"]
