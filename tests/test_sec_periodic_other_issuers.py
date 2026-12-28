from datetime import date

import pandas as pd
import pytest

from deepstock.data.store import DataQualityError

from scripts import report_sec_periodic_other_issuers as review


def sample():
    day = date(2024, 5, 31)
    start = date(2024, 1, 1)
    table = pd.DataFrame([dict(symbol=k, cik=8, status="matched", valid_from=start, valid_to=day)
                          for k in ("A", "B")])
    return table, [dict(start=start.isoformat(), end=day.isoformat())], dict(source_start="2024-01-01", source_end="2024-12-31")


@pytest.mark.parametrize("stamp,a,b,code", [
    ("2024-05-31", True, False, "unique"), ("2024-05-31", False, False, "not_member"),
    ("2024-05-31", True, True, "multi_class"), ("2024-06-30", True, True, "unmapped"),
])
def test_no_liquidity_resolution(stamp, a, b, code):
    df, v, meta = sample()
    result = review.security(8, stamp, df, {"A": v if a else [], "B": v if b else []}, meta)
    assert result["state"] == code and bool(result["identity"]) == (code == "unique")


def test_unknown_is_separate():
    df, _, meta = sample()
    assert review.security(8, "2024-05-31", df, {"A": []}, meta)["state"] == "unknown"


def test_month_must_be_observed():
    df, _, meta = sample()
    with pytest.raises(DataQualityError):
        review.security(8, "2025-01-31", df, {}, meta)


def test_queue_only_needs_unique_and_both_missing():
    base = dict(form="10-Q", first=1, month="same", cik=8, missing=["q", "prior"], status="missing_both")
    rows = [dict(base, mapping={"state": "unique"}, review_needed=False),
            dict(base, mapping={"state": "multi_class"}, review_needed=True)]
    result = review.profile(rows)
    assert result["filings"] == 2 and result["documents"] == 2 and result["missing_pairs_unique"] == 1
