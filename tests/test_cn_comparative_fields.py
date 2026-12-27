"""Synthetic controls for the four independent comparative evidence levels."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_comparative_fields as study
from scripts.cn_release_stream import amount


NOW, COMPARISON, BEFORE = map(amount, [-221123, 123011, 123012])
ROW = ["native", 10, "explicit_before_first", NOW, COMPARISON, BEFORE]


def test_only_one_location_can_establish_a_comparison_and_before_column():
    rows = [ROW, ["layout", 12, "dated_consolidated", NOW, COMPARISON, None]]
    seen = study.amounts(rows)
    assert seen["current"] == NOW and seen["compared"] == COMPARISON and seen["before"] == BEFORE
    assert seen["pair_locations"] == [r[:3] for r in rows] and seen["before_locations"] == [ROW[:3]]
    changed = study.amounts(rows + [ROW[:-1] + [amount(-123012)]])
    assert changed["conflicting"] and not changed["before"] and changed["compared"] == COMPARISON
    altered = study.amounts(rows + [ROW[:3] + [amount(221123), COMPARISON, BEFORE]])
    assert altered["conflicting"] and not any(altered[k] for k in ("current", "compared", "before"))


def test_detached_before_value_invalid_and_no_relabelled_comparison():
    with pytest.raises(DataQualityError):
        study.amounts([ROW[:4] + [None, BEFORE]])
    with pytest.raises(DataQualityError):
        study.amounts([["layout", 12, "dated_four", NOW, COMPARISON, BEFORE]])
    alone = study.amounts([["native", 1, "cumulative_only", NOW, None, None]])
    assert alone["current"] == NOW and not alone["compared"] and not alone["before"]
    assert not alone["pair_locations"] and not alone["before_locations"]


def interim():
    return dict(period="20160331", complete=True, common=[ROW[1:]], pages=15,
                physical=dict(common=[[14, "dated_consolidated", NOW, COMPARISON]]))


def test_layout_is_independent_and_annual_has_no_interim_column():
    assert study.cells(interim(), include_layout=False) == [ROW]
    assert study.cells(interim(), include_layout=True)[1][4:] == [COMPARISON, None]
    year = dict(interim(), period="20161231", common=[[2, "statement", NOW]])
    values = study.amounts(study.cells(year, include_layout=True))
    assert values["current"] == NOW and not values["compared"] and not values["before"]


@pytest.mark.parametrize("row", [
    [0, "explicit_before_first", NOW, COMPARISON, BEFORE],
    [16, "summary_pair", NOW, COMPARISON, None],
    [1, "summary_pair", NOW, None, None],
    [1, "cumulative_only", NOW, COMPARISON, None],
    [1, "summary_pair", NOW, COMPARISON, BEFORE],
    [1, "explicit_after_first", NOW, COMPARISON, None],
    [1, "statement_pair", "unsigned", COMPARISON, None],
    [1, "statement_pair", NOW],
])
def test_ambiguous_signed_locations_are_rejected(row):
    with pytest.raises(DataQualityError):
        study.cells(dict(interim(), common=[row]), include_layout=False)


def test_incomplete_transcript_cannot_support_a_position():
    with pytest.raises(DataQualityError):
        study.cells(dict(interim(), complete=False), include_layout=True)
    assert study.cells(dict(interim(), complete=False, common=[], physical=None), include_layout=True) == []


def annual(total, distance, opposite=False, zero=False):
    quarters = [1, *[amount(v) for v in (3, 4, 5, total - 12, 3, 7, 12, total)]]
    same = amount(total) == NOW
    cell = [2, "summary", NOW]
    source = dict(cells=[[2, 10, *cell[1:]]], quarters=[[1, 4, *quarters[1:]]])
    return dict(complete=True, period="20161231", pdfium=source, pypdf=deepcopy(source), common=[cell],
                quarters=[quarters], conflict=[False], competing=False, checked_sum=True, balanced=same,
                physical=dict(quarter=dict(distance=distance, opposite=opposite, zero=zero)))


def test_signed_sum_never_converts_a_one_fen_difference_into_agreement():
    assert study.quarter(annual(-221123, "equal")) == "equal"
    assert study.quarter(annual(-221122, "through_two_fen")) == "through_two_fen"
    assert study.quarter(annual(221123, "larger", True)) == "opposite"
    assert study.quarter(annual(0, "larger", zero=True)) == "zero"
    assert study.quarter(interim()) == "interim"
    bad = annual(-221122, "equal")
    with pytest.raises(DataQualityError):
        study.quarter(bad)
    bad["pypdf"]["quarters"][0][-1] = amount(1)
    with pytest.raises(DataQualityError):
        study.quarter(bad)


def paper(**overrides):
    defaults = dict(code="000028", period="20160331", stamp="20160426", label="unmarked", complete=True,
                    publisher="direct", anchors=[], legal="a" * 64, native_warnings=[], warnings=[],
                    scope_blocked=[], signed_blocked=[], combined=study.amounts([ROW]), native=study.amounts([ROW]))
    defaults.update(overrides)
    return defaults


def test_stricter_checks_can_only_remove_an_original_approval():
    group = {0: paper(), 1: paper(signed_blocked=[3]), 2: paper(signed_blocked=[4], scope_blocked=[4]),
             3: paper(native_warnings=["no_shared_column"]), 4: paper(publisher="name_only"),
             5: paper(warnings=["competing_values"]), 6: paper(label="qualified"),
             7: paper(warnings=["quarter_warning"]), 8: paper(complete=False)}
    assert [study.support(group, k)["current"] for k in study.LEVELS] == [3, 4, 3, 2]
    assert study.support(group, "signed") == dict(current=2, paired=2, before=2)
    with pytest.raises(DataQualityError):
        study.clean(paper(), "automatic")


@pytest.mark.parametrize("change", [
    {"publisher": "name_only"}, {"period": "20160630"}, {"stamp": "20160426"},
    {"code": "000029"}, {"legal": "b" * 64}, {"complete": False}, {"label": "cancelled"},
])
def test_only_strictly_earlier_verified_identity_is_usable(change):
    first = paper(period="20151231", stamp="20160425")
    second = paper(publisher="earlier", anchors=["old"])
    study.link({"old": first, "now": second})
    with pytest.raises(DataQualityError):
        study.link({"old": dict(first, **change), "now": second})


def test_positions_are_compulsory_and_a_partial_population_cannot_be_mislabelled(tmp_path):
    with pytest.raises(DataQualityError):
        study.verify_positions(tmp_path, {}, study.HELD_SOURCES, {})
    with pytest.raises(DataQualityError):
        study.compile_set(tmp_path, {"unlisted": []}, {})
    assert set(study.HELD_SOURCES) == set(study.HELD_POSITIONS) == {"large", "previous", "server"}
    assert sum(study.INVENTORY[k][0] for k in study.HELD_SOURCES) == 1109
