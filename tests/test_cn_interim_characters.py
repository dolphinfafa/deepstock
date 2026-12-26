"""Physical coordinates, independent of the target earnings value."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_interim_characters as check


def box(x, value, y=10):
    return check.Word(x, y, x + 6, y + 10, value)


def test_whitespace_and_large_gaps_preserve_a_detached_sign():
    words = check.words([box(10, "-"), box(16, "4"), box(22, "0"), None, box(28, "-"),
                         box(39, "9"), box(46, "6"), box(15, "8", 22)])
    assert [w.value for w in words] == ["-40", "-", "96", "8"]
    assert words[0].box() == [10, 10, 28, 20]


def test_different_baselines_or_overlapping_glyphs_stay_apart():
    assert len(check.words([box(10, "7"), box(16, "5", 14), box(16, "2", 14)])) == 3
    assert check.words([None]) == []


def test_identical_page_scope_and_context():
    r = dict(pages=8, selected=[1, 4, 8])
    assert check.groups(r, False) == ([1, 4, 8], [1, 2, 3, 4, 6, 7, 8])
    assert check.groups(r, True) == (list(range(1, 9)),) * 2
    with pytest.raises(DataQualityError):
        check.groups(dict(r, selected=[8, 8]), False)


def test_keep_a_wrong_amount_and_never_count_a_duplicate_twice():
    base = dict(role="summary", page=2, token="x")
    new = dict(role="consolidated", page=5, token="x")
    prior = dict(considered=2, expanded=True, digest="same", cells=[base], checked="insufficient", contrary=False)
    current = dict(selected=[2, 5], expanded=True, source="same", cells=[base, base, new, dict(new, token="y")])
    outcome = check.compare(prior, current, "x")
    assert outcome["repeated"] == 1 and outcome["different"] == [3]
    assert outcome["shared"] == [[2, "summary"]]
    assert outcome["added"] == [[5, "consolidated"]]
    with pytest.raises(DataQualityError):
        check.compare(prior, dict(current, source="another"), "x")
