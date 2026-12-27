"""Synthetic, independent verification of the ordered SEC pieces and earlier baseline."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_us_departure_extracts import fingerprint
from scripts.report_us_departure_fragments import partition, positions, totals
from scripts.report_us_departure_omissions import describe

ACC = "0000000001-24-000001"
A, B = "a"*36, "b"*40
REF = fingerprint(ACC, "support", A+B)
STATS = describe(ACC, {(A, B)})


def test_multiple_occurrences_and_ordered_search():
    assert positions(ACC, A+"ac"+B, STATS[2]) == [[[0, 36], [1, 37]], [[38, 78]]]
    assert positions(ACC, B+"c"+A, STATS[2]) == [[[41, 77]], [[0, 40]]]
    assert positions("0000000001-24-000002", A+"c"+B, STATS[2]) == [[], []]


def test_body_only_does_not_supply_the_item_and_original_does_not_change():
    value = partition(ACC, A, A+"x"+B, "unverified", REF, STATS)
    assert value["section"] == "absent" and value["body"] == "ordered"
    assert value["original"] == "unverified"
    result = totals([dict(observations=[value], equal=True)])
    assert result["locations"] == {"unverified/absent/ordered": 1}
    assert result["files_in_item"] == 0 and result["files_in_body"] == 1
    assert result["pieces"] == 2 and result["same_section"] == 1


def test_cannot_claim_a_complete_quote_by_omitting_short_text():
    stats = describe(ACC, {(A, "if", B)})
    ref = fingerprint(ACC, "support", A+"if"+B)
    row = partition(ACC, A+B, A+B, "unverified", ref, stats)
    assert row["kind"] == "short" and "body" not in row
    with pytest.raises(DataQualityError):
        partition(ACC, A+B, A+B, "unverified", ref, STATS)


def test_exact_and_ambiguous_locations_are_both_retained():
    item = A+"foreign"+B
    row = partition(ACC, item, item+"extra"+item, "unverified", REF, STATS)
    assert row["section"] == "ordered" and row["body"] == "ambiguous"
    # The final "a" in the separator also begins an overlapping match before the repeated string.
    assert row["body_locations"][0][1][0] == len(item)+4
    clean = partition(ACC, item, item+"extras"+item, "unverified", REF, STATS)
    assert clean["body_locations"][0][1][0] == len(item)+6
