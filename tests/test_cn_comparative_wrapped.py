"""One-reader explicit labels and independent position checks on split comparative rows."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_comparative_adjustments as controls
from scripts import report_cn_comparative_wrapped as wrap


NOW, AFTER, BEFORE = map(wrap.amount, [-123456, -1234567, 1200000])
CLAIM = ["pypdf", 23, "explicit_after_first", [NOW, AFTER, BEFORE]]
CELL = [4, 23, "explicit_after_first", NOW, AFTER, BEFORE]


def native(both=True):
    return dict(period="20130930", complete=True, pdfium=dict(cells=[CELL.copy()] if both else []),
                pypdf=dict(cells=[CELL.copy()]), common=[[4, *CELL[2:]]] if both else [])


def paper(original, before=None, warnings=()):
    return dict(complete=original["complete"], native=dict(before=before), source_record=controls.pin(original),
                combined=dict(current=NOW, compared=AFTER, before=before), warnings=list(warnings))


def test_explicit_one_reader_is_not_an_absent_adjustment():
    single = native(False)
    observed = controls.examine(single, paper(single))
    assert observed["state"] == "one_reader" and observed["readers"] == [0, 1] and not observed["common"]
    single["pypdf"]["cells"] = []
    assert controls.examine(single, paper(single)) is None
    with pytest.raises(DataQualityError):
        controls.examine(single, paper(single, BEFORE))


def test_complete_signed_support_and_nonunique_or_misplaced_cells():
    original = native()
    assert controls.examine(original, paper(original, BEFORE))["state"] == "shared"
    assert controls.examine(original, paper(original))["state"] == "not_unique"
    original["pypdf"]["cells"][0][0] = 5
    with pytest.raises(DataQualityError):
        controls.examine(original, paper(original, BEFORE))
    original["common"] = []
    assert controls.examine(original, paper(original))["state"] == "different_positions"
    original["complete"] = False
    assert controls.examine(original, paper(original))["state"] == "incomplete"


def test_no_suppression_of_alternative_before_value():
    original = native()
    original["pdfium"]["cells"].append([*CELL[:-1], NOW])
    with pytest.raises(DataQualityError):
        controls.examine(original, paper(original, BEFORE))
    observed = controls.examine(original, paper(original, BEFORE, ["competing_values"]))
    assert observed["state"] == "competing"


def points():
    rows = [
        [(50, "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01")],
        [(325, "\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b")],
        [(195, "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b"), (480, "\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf")],
        [(350, "(1-9\u6708)")],
        [(200, "(1-9\u6708)"), (500, "(%)")],
        [(316, "\u8c03\u6574\u540e"), (411, "\u8c03\u6574\u524d")],
        [(80, "\u8425\u4e1a\u6536\u5165"), (215, "3,997,555.42"), (300, "53,394,883.77"),
         (395, "63,394,883.77"), (518, "-90.13")],
        [(95, "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1")],
        [(199, "-1,234.56"), (301, "-12,345.67"), (399, "12,000.00"), (517, "\u4e0d\u9002\u7528")],
        [(95, "\u4e1c\u7684\u51c0\u5229\u6da6")],
    ]
    return [(x, 800 - i * 15, s) for i, row in enumerate(rows) for x, s in row]


def replace(values, source, new):
    return [(x, y, new if s == source else s) for x, y, s in values]


def test_column_roles_come_from_headings_not_amounts():
    positions = points()
    hit, = wrap.positioned(positions, "20130930")
    assert hit["data"] == [NOW, AFTER, BEFORE] and hit["label"] == CLAIM[2] and not hit["equal"]
    reverse = [(x, y, {"\u8c03\u6574\u524d": "\u8c03\u6574\u540e", "\u8c03\u6574\u540e": "\u8c03\u6574\u524d"}.get(t, t)) for x, y, t in positions]
    changed, = wrap.positioned(reverse, "20130930")
    assert changed["data"] == [NOW, BEFORE, AFTER] and changed["label"] == "explicit_before_first"


@pytest.mark.parametrize("current, wrong", [
    ("\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01", "\u5355\u4f4d:\u4e07\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01"), ("(1-9\u6708)", "(7-9\u6708)"),
    ("\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b", "\u4e0a\u5e74\u5ea6\u672b"), ("\u8425\u4e1a\u6536\u5165", "\u51c0\u5229\u6da6"), ("\u4e1c\u7684\u51c0\u5229\u6da6", "\u4e1c\u7684\u51c0\u8d44\u4ea7"),
    ("\u4e1c\u7684\u51c0\u5229\u6da6", "\u4e1c\u7684\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca\u7684\u51c0\u5229\u6da6"), ("\u8c03\u6574\u524d", "\u8c03\u6574\u540e"),
    ("-12,345.67", "12,345.67%"), ("-1,234.56", "(1,234.56)"), ("\u4e0d\u9002\u7528", "-12,345.67\u5143"),
])
def test_changed_unit_duration_owner_or_ambiguous_sign_fails(current, wrong):
    assert not wrap.positioned(replace(points(), current, wrong), "20130930")


def test_no_heading_inheritance_across_another_statement():
    version = points() + [(80, 794, "\u5408\u5e76\u73b0\u91d1\u6d41\u91cf\u8868")]
    assert not wrap.positioned(version, "20130930")
    assert not wrap.positioned(points(), "20130630")
    assert not wrap.positioned(points(), "20131231")
    assert not wrap.column_bounds([(10, "\u8c03\u6574\u540e\u8c03\u6574\u524d")])
    assert not wrap.column_bounds([(50, "\u8c03\u6574\u540e"), (56, "\u8c03\u6574\u524d")])


def test_native_position_must_also_agree_with_both_physical_views():
    p = {reader: points() for reader in controls.READERS}
    row = dict(native(False), status="direct", source="abc", conflict=[False, False, False])
    success = wrap.assess(row, [CLAIM], p)
    assert success["status"] == "same" and success["native"] == ["pypdf"]
    mismatch = deepcopy(CLAIM)
    mismatch[-1][1] = NOW
    assert wrap.assess(row, [mismatch], p)["status"] == "mismatch"
    assert wrap.assess(dict(row, conflict=[True]), [CLAIM], p)["status"] == "original_warning"
    p["pdfium"] = replace(points(), "-1,234.56", "1,234.56")
    assert wrap.assess(row, [CLAIM], p)["status"] == "disagree"
    p["pdfium"] = []
    assert wrap.assess(row, [CLAIM], p)["status"] == "unresolved"


def test_duplicate_table_never_selects_the_candidate_with_a_familiar_number():
    t = points()
    copies = t + [(x, y - 200, s) for x, y, s in t]
    row = dict(native(False), status="direct", source="abc", conflict=[False])
    assert wrap.assess(row, [CLAIM], dict(pdfium=t, pypdf=copies))["status"] == "ambiguous"
