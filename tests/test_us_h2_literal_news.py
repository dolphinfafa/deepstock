"""Compare each article field with exactly one filing section or attachment at a time."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_us_h2_literal_news import agree, compare, counts, examine, match


def test_the_same_role_and_departure_in_different_attachments_are_not_a_joint_match():
    item = examine("CEO steps down")
    first = examine("CEO is appointed")
    second = examine("CFO steps down")
    assert compare(item, [first, second]) == ["family", "role"]
    assert agree(item, examine("The CEO replied. A director stepped down.")) == ["both", "family", "role"]
    assert agree(item, examine("The CEO stepped down.")) == ["both", "family", "joined", "role", "split"]


def test_articleless_accession_and_missing_attachment_survive():
    public = dict(filing=["a"], primary=examine("A CEO will step down."), supplemental=[])
    provider = dict(filing=["a"], articles=[])
    row = dict(key=["a"], articles=[], exhibits=0, primary=True, secondary=False, classes=0)
    joined = match(public, provider, row, {})
    assert joined["articles"] == [] and joined["exhibits"] == 0
    assert counts([joined])["issuer"] == {"filings": 1}
    with pytest.raises(DataQualityError, match="filing|attribution"):
        match(public, dict(provider, filing=["b"]), row, {})
