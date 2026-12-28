import pytest

from deepstock.data.store import DataQualityError
from scripts.report_sec_periodic_linked_coverage import disposition


def record(state, status):
    mapping = dict(state=state, identity="one" if state == "unique" else None)
    return dict(group="same_issuer", outside_linked=False, status=status,
                review_needed=state != "unique", mapping=mapping)


@pytest.mark.parametrize("state,status,result", [
    ("unique", "both_verified", "held"), ("unique", "no_prior", "no_prior"),
    ("multi_class", "missing_both", "multi_class"), ("unique", "missing_both", "collect"),
    ("not_member", "missing_both", "not_member"),
])
def test_account_for_every_membership_and_receipt_state(state, status, result):
    row = record(state, status)
    assert disposition(row) == result
    with pytest.raises(DataQualityError):
        disposition(dict(row, review_needed=not row["review_needed"]))


def test_different_roster_or_one_sided_input():
    with pytest.raises(DataQualityError):
        disposition(record("unique", "only_current"))
    with pytest.raises(DataQualityError):
        disposition(dict(record("unique", "missing_both"), group="other_issuer"))
