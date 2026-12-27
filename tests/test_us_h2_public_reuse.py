"""A complete normalized field has to occur in one document from the requested filing."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.us_h2_news_fields import fingerprint, normalize
from scripts.us_h2_public_reuse import found


KEY = "0000000001-24-000032"
FIELD = normalize("Illustrative corporate notification of an upcoming announcement")


def test_document_boundaries_are_not_concatenated():
    q = fingerprint(KEY, "support", FIELD)
    assert not found(KEY, [q], "original", "primary", [FIELD[:30], FIELD[30:]])
    assert not found(KEY, [q], "original", "primary", [FIELD[:-1]])
    assert found(KEY, [q], FIELD, "other" + FIELD, [FIELD + FIELD, FIELD]) == [[q, ["section", "primary", 0, 1]]]
    assert not found(KEY[:-1] + "4", [q], FIELD, FIELD, [FIELD])


def test_short_or_repeated_requests_are_rejected():
    q = fingerprint(KEY, "support", FIELD)
    for invalid in ([q, q], [[10, q[1]]], [[len(FIELD), "different"]]):
        with pytest.raises(DataQualityError):
            found(KEY, invalid, FIELD, FIELD, [])
    with pytest.raises(DataQualityError):
        found(KEY, [q], FIELD, FIELD, [""])
