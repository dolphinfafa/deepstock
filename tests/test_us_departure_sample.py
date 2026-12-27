"""The development source sample exports public filing keys only."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_us_departure_sample as sample


def test_identity_binds_issuer_and_filing_day():
    row = dict(cik="23", accession="0000000023-24-000006", form="8-K", session="2024-01-05",
               filing_date="2024-01-02", private_name="private")
    key = sample.public_key(row)
    assert key == ["0000000023", row["accession"], "2024-01-02"] and "private" not in key
    for bad in (dict(form="8-K/A"), dict(cik="0"), dict(session="2025-01-03"),
                dict(filing_date="2024-02-01"), dict(accession="file")):
        with pytest.raises(DataQualityError):
            sample.public_key(dict(row, **bad))


def test_preserves_digits_in_normalization_and_rejects_duplicate_accessions(monkeypatch):
    assert sample.normalize("ITem 5.02\nCompEnSation") == "item502compensation"
    row = dict(cik="23", accession="0000000023-24-000006", form="8-K", session="2024-01-05",
               filing_date="2024-01-02")
    monkeypatch.setattr(sample, "selected_records", lambda _: [row]*117)
    with pytest.raises(DataQualityError, match="population"):
        sample.cohort(None)
