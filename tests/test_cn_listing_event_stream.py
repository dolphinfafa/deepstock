import pytest

from deepstock.data.store import DataQualityError
from deepstock.research.portfolio.adapters.cn_listing_events import (
    ListingEvent, missing_states, suspended_listings,
)


A, B = "000033.SZ", "600001.SH"


def event(pub="20100301", day="20100302", kind="start", *, symbol=A):
    return ListingEvent(symbol, day, pub, kind, "1"*64)


def test_future_exit_can_neither_clear_nor_disclose_a_prior_gap():
    opening = event()
    closing = event("20100715", "20100720", "resumption")
    full = [closing, opening]
    assert suspended_listings(full, "20100301", as_of="20100301") == {}
    for day in ["20100302", "20100715", "20100719"]:
        visible = suspended_listings(full, day, as_of=day)
        assert visible == {A: opening} == suspended_listings([opening], day, as_of=day)
    assert suspended_listings(full, "20100720", as_of="20100720") == {}
    assert suspended_listings(full, "20100401", as_of="20100803") == {A: opening}


def test_delayed_publication_needs_a_separate_clock():
    delayed = event("20100308")
    assert not suspended_listings([delayed], "20100302", as_of="20100308")
    assert suspended_listings([delayed], "20100302", as_of="20100309") == {A: delayed}
    with pytest.raises(DataQualityError):
        suspended_listings([delayed], "20100302", as_of="20100301")


def test_independent_notes_and_distinct_symbols():
    first, other = event(), event(symbol=B)
    notes = [event("20100307"), other, event("20100305"), first]
    assert suspended_listings(notes, "20100310", as_of="20100310") == {A: first, B: other}
    assert suspended_listings(notes[::-1], "20100310", as_of="20100310") == {A: first, B: other}
    with pytest.raises(DataQualityError):
        suspended_listings(notes+[first], "20100310", as_of="20100310")


@pytest.mark.parametrize("kind", ["delisting", "delisting_trading", "resumption"])
def test_ending_is_not_a_quote(kind):
    end = event("20100308", "20100309", kind)
    with pytest.raises(DataQualityError):
        suspended_listings([end], "20100309", as_of="20100309")
    assert suspended_listings([event(), end], "20100309", as_of="20100309") == {}
    if kind != "resumption":
        with pytest.raises(DataQualityError):
            suspended_listings([event(), end, event("20100401", "20100402")], "20100403", as_of="20100403")


@pytest.mark.parametrize("kind", ["limit", "coverage_limit", "start_pending", "unknown"])
def test_artificial_boundary_is_never_an_event(kind):
    with pytest.raises(DataQualityError):
        event(kind=kind)


def test_no_overlap_with_halts_quotes_or_unknown_rows():
    assert missing_states({A: event()}, {A, B}, set(), set()) == {A: event(), B: None}
    for absent, quoted, halted in [({A}, {A}, set()), ({A}, set(), {A}), ({A}, {B}, {B}), ({B}, set(), set())]:
        with pytest.raises(DataQualityError):
            missing_states({A: event()}, absent, quoted, halted)


def test_secondary_duplicates_fail_in_every_order():
    items = [event(), event("20100304"), event("20100304")]
    for seq in [items, items[::-1]]:
        with pytest.raises(DataQualityError):
            suspended_listings(seq, "20100310", as_of="20100310")
    with pytest.raises(DataQualityError):
        missing_states({A: event(symbol=B)}, {A}, set(), set())
