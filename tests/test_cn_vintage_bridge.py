"""Development dates, version ties, stale components and native public copies."""
from collections import Counter
from itertools import permutations

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_vintage_bridge as review


CODE = "600001.SH"
CUTOFF = "20160429"
P = "20151231"
D = "20160326"


def row(typ="5", period=P, stamp=D, value=-35.01):
    return dict(ts_code=CODE, end_date=period, f_ann_date=stamp, report_type=typ, n_income_attr_p=value,
                ann_date="20160201", update_flag=1)


def index(*rows, typ="5"):
    return review.index(rows, CODE, typ, Counter())


def doc(state="unmarked", day=D, value=-35.01):
    return dict(period=P, publication=day, state=state,
                amount_sha256="" if value is None else review.amount_digest(value))


def test_explicit_typed_supplement_and_strict_timing():
    counts = Counter()
    hist = review.index([row(), row(), row(stamp="20210101"), row(stamp=None),
                         row(stamp=P), row(stamp=CUTOFF, value=-33)], CODE, "5", counts)
    assert counts["no_actual"] == counts["after_end"] == counts["invalid_period"] == counts["repeated_value"] == 1
    assert not review.visible(hist, D)
    assert review.visible(hist, CUTOFF)[P] == (D, {doc()["amount_sha256"]})
    assert review.visible(hist, "20160430")[P][0] == CUTOFF
    with pytest.raises(DataQualityError):
        review.visible(hist, "20210131")
    for bad in (row("4"), row(value=0.123), dict(row(), ts_code="000001.SZ")):
        with pytest.raises(DataQualityError):
            index(bad)


def test_subfen_comparison_stops_agreement_even_with_a_matching_same_day_row():
    values = [row("4", value=5.028), row("4", value=5.03)]
    counts = Counter()
    hist = review.index(values, CODE, "4", counts)
    assert counts["quarantined_subfen"] == counts["ties"] == 1 and counts["missing_amount"] == 0
    assert hist[P][D] == {None, review.amount_digest(5.03)}
    base = review.visible(index(row(value=5.03)), CUTOFF)
    assert review.comparison(review.visible(hist, CUTOFF), base) == "tie_or_null"
    assert review.comparison(review.visible(index(values[0], typ="4"), CUTOFF), base) == "tie_or_null"
    with pytest.raises(DataQualityError):
        index(row("1", value=5.028), typ="1")


def test_ties_never_use_provider_order_or_update_flag():
    rows = [row(), row(), dict(row(value=2.25), update_flag=0)]
    for perm in permutations(rows):
        five = index(*perm)
        assert review.snapshot(review.visible(five, CUTOFF))[0] == "conflicting_input"
        assert review.compare_copy(doc(), five) == "uncertain_provider"
    one = index(row("1", value=100), typ="1")
    five = index(row())
    joined = review.union(one, five)
    assert review.snapshot(review.visible(joined, CUTOFF))[0] == "conflicting_input"
    assert review.snapshot(review.visible(one, CUTOFF))[0] == "available"
    assert review.change(review.visible(one, CUTOFF), review.visible(joined, CUTOFF)) == "conflicting_input"


def test_later_comparative_cannot_become_an_original():
    v5 = index(row())
    four = index(row("4", stamp="20160501", value=10), typ="4")
    candidate = review.visible(v5, CUTOFF)
    assert review.comparison(review.visible(four, CUTOFF), candidate) == "none"
    assert review.comparison(review.visible(four, "20160502"), candidate) == "different"
    assert review.compare_copy(doc(), four) == "another_date"


def test_prior_annual_and_interim_must_both_be_visible():
    q = "20150331"
    base = review.visible(index(row("1", "20160331", "20160420", 4), typ="1"), CUTOFF)
    five = index(row(), row(period=q, stamp="20150420"))
    assert review.snapshot(base)[0] == "incomplete"
    assert review.snapshot({**base, **review.visible(index(row()), CUTOFF)})[0] == "incomplete"
    added = review.visible(five, CUTOFF)
    candidate = {**base, **added}
    assert review.change(base, candidate) == "added_only"
    docs = {P: [doc()], q: [dict(doc(day="20150420"), period=q)]}
    flags, result = review.trace_gap((P, q), CUTOFF, docs, added, candidate, "added_only", "none")
    assert all(flags.values()) and result == "exact"
    for state, comp in [("new_current", "none"), ("added_only", "different"), ("added_only", "tie_or_null")]:
        assert not review.trace_gap((P, q), CUTOFF, docs, added, candidate, state, comp)[0]["screened"]
    flags, label = review.trace_gap((P, q), CUTOFF, docs, {P: added[P]}, candidate, "incomplete", "none")
    assert not flags["all_dated"] and "no_candidate" in label


def test_later_title_warning_or_conflict_never_certifies_first_copy():
    entry = review.visible(index(row()), CUTOFF)[P]
    cases = [([], "no_document"), ([doc(day=CUTOFF)], "too_late"), ([doc(), doc()], "copy_tie"),
             ([doc(value=None)], "precision"), ([doc("cancelled")], "title_warning"),
             ([doc("previous")], "title_warning"), ([doc(), doc("updated", "20160420")], "different_date"),
             ([doc(), doc("updated", "20160420", 35.01)], "different_value"),
             ([doc(), doc(day=CUTOFF, value=35.01)], "exact")]
    for docs, outcome in cases:
        assert review.public_check(docs, CUTOFF, entry) == outcome
    assert review.public_check([doc()], CUTOFF, None) == "no_candidate"


def test_new_current_can_make_an_apparently_complete_filing_incomplete():
    old = review.visible(index(row()), CUTOFF)
    q1 = index(row(period="20160331", stamp="20160428"))
    assert review.change(old, {**old, **review.visible(q1, CUTOFF)}) == "incomplete"
    assert review.snapshot(review.visible(index(row(), row(value=None, stamp="20160416")), CUTOFF))[0] == "incomplete"
    assert review.change(old, review.visible(index(row(stamp="20160416", value=-35.02)), CUTOFF)) == "changed_value"
    assert review.change(old, review.visible(index(row(stamp="20160416")), CUTOFF)) == "changed_date"
