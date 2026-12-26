"""Prior interim conflicts stay unresolved until a visible replacement or a new term."""
import pytest

from deepstock.data.store import DataQualityError
from deepstock.research.portfolio.fundamentals import earnings_vintages
from scripts.report_cn_prelisting import compare_terms, component_conflicts, role_at


def example():
    rows = [("20150630", "20160809", 5, 0), ("20150630", "20160809", 4, 1),
            ("20151231", "20160809", 9, 1), ("20160630", "20160809", 6, 1),
            ("20150630", "20160930", 4, 1), ("20160930", "20161024", 7, 1)]
    return [dict(ts_code="issuer", end_date=p, f_ann_date=d, report_type="1",
                 n_income_attr_p=t, update_flag=f) for p, d, t, f in rows]


def test_strict_publication_and_supersession_match_original_component_flags():
    rows = example()
    states, stats = earnings_vintages("issuer", rows, "20161231")
    assert stats["conflicting_vintages"] == stats["conflicts_with_both_update_flags"] == 1
    cuts = ["20160809", "20160831", "20160930", "20161031"]
    assert component_conflicts(states, cuts) == cuts[1:3]
    with pytest.raises(DataQualityError):
        component_conflicts(states[::-1], cuts)
    keys = [(r["end_date"], r["f_ann_date"]) for r in rows]
    assert [role_at(keys, "20150630", "20160809", x) for x in cuts] == [
        "not_visible", "interim", "interim", "superseded"]
    assert role_at(keys, "20151231", "20160809", cuts[-1]) == "annual"
    assert role_at(keys, "20160630", "20160809", cuts[-1]) == "not_required"
    assert role_at(keys, "20160930", "20161024", cuts[-1]) == "current"
    with pytest.raises(DataQualityError):
        role_at(keys, "20140930", "20160809", cuts[-1])


def test_annual_uses_one_term_and_ignores_previous_interim():
    keys = [("20151231", "20160324"), ("20150930", "20151104")]
    assert role_at(keys, *keys[0], "20160331") == "current"
    assert role_at(keys, *keys[1], "20160331") == "not_required"


@pytest.mark.parametrize("entries,label", [
    ([], "absent"),
    ([("A", "a"), ("A", "b")], "same_date_both"),
    ([("A", "a"), ("B", "b")], "same_date_partial"),
    ([("B", "a"), ("C", "b")], "other_date_both"),
    ([("B", "b")], "other_date_partial"),
    ([("A", "c")], "same_date_different"),
    ([("B", "c")], "other_date_different"),
])
def test_comparison_dates_and_both_values_are_kept_separate(entries, label):
    assert compare_terms(["a", "b"], "A", entries) == label
