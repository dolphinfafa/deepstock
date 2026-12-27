"""A later citation does not assign a date to another fiscal period or an earlier cutoff."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_excerpt_dates as dates


def test_original_claim_must_be_visible_and_concern_the_same_period():
    row = dict(issuer="000587", period="20191231", stamp="20200501",
               chronology={"timing": [dict(date="20200430")]})
    claim = dict(issuer="000587", period="20191231", cited="20200430", published="20200617")
    claims = {("000587", "20191231"): claim}
    assert not dates.claim_at(row, "20200617", claims)["available"]
    assert dates.claim_at(row, "20200618", claims)["available"]
    assert not dates.claim_at(dict(row, period="20200331"), "20200618", claims)["cited"]
    claim["cited"] = "20200501"
    with pytest.raises(DataQualityError):
        dates.claim_at(row, "20200618", claims)


def test_noncontiguous_components_rejected():
    rows = [[i, 2, 3, 4] for i in range(4)]
    checks = dates.additions(rows, rows)
    assert checks["parent"][2] == dates.amount(10)
    with pytest.raises(DataQualityError):
        dates.additions(rows, rows[:-1])
