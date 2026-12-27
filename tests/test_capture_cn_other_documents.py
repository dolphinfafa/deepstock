"""The archive check cannot become an arbitrary URL collector."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.capture_cn_other_documents import claims, validate_claim

PATH = "finalpage/2017-04-21/123456.PDF"
VALID = ["000030", "20161231", "20170421", 1200]


def test_locked_missing_set_only():
    assert validate_claim(PATH, VALID) == "1231"
    with pytest.raises(DataQualityError, match="fixed"):
        claims({PATH: VALID})


def test_leads_are_never_full_filings():
    lead = "finalpage/2012-04-13/60824100.PDF"
    assert validate_claim(lead, ["002669", "listing", "20120413", 602]) == "lead"
    with pytest.raises(DataQualityError, match="special"):
        validate_claim(lead, ["002669", "20120331", "20120413", 602])


@pytest.mark.parametrize("path,row", [
    ("https://example.org/" + PATH, VALID), ("../" + PATH, VALID), (PATH + "?query", VALID),
    (PATH, [*VALID[:3], 9000]), (PATH, [*VALID[:3], True]), (PATH, [*VALID[:2], "20170422", 1200]),
    (PATH, ["000030", "20171231", *VALID[2:]]), (PATH, ["000030", "20161530", *VALID[2:]]),
    ("finalpage/2022-04-21/123456.PDF", ["000030", "20211231", "20220421", 1200]),
])
def test_no_alternate_path_date_size_or_period(path, row):
    with pytest.raises(DataQualityError):
        validate_claim(path, row)


def test_capacity_extension_requires_original_receipts(monkeypatch):
    from scripts import capture_cn_other_documents as review

    proposal = {str(i): ["code", "time", "date", 1000] for i in range(288)}
    monkeypatch.setattr(review, "MANIFEST", review.pin(proposal))
    assert review.provision(proposal, {}) == review.BUDGET
    with pytest.raises(DataQualityError, match="prefix"):
        review.provision(proposal, {k: ["a" * 64, "date", 1000] for k in list(proposal)[:281]})
    with pytest.raises(DataQualityError, match="Unplanned"):
        review.provision(proposal, {"else": []})
