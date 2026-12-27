"""The reconciliation must preserve disputes and require the same underlying issuer case."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_primary_evidence as ledger


def test_disagreements_in_one_advancing_period_are_not_equal():
    row = dict(roles={"first": {"exact": "conflict"}, "second": {"exact": "equal"}}, agreement={"exact": False})
    assert ledger.advance(row)["finding"] == "disagreeing_versions"
    with pytest.raises(DataQualityError):
        ledger.advance(dict(row, agreement={"exact": True}))


def test_no_identity_upgrade_across_different_observations():
    checks = dict(linked=False, clear=False, previous_dispute=False, same=True, changed=False, earlier=False,
                  marked=False, tied=False)
    item = dict(tests=checks, source="key", category="identity", normal=True, fields={"a": "original"})
    newer = dict(source=ledger.pin(item), fields=True, single=True, normal=True, resolved={"combined": True})
    assert ledger.primary(item, item, newer)["sole"]
    with pytest.raises(DataQualityError):
        ledger.primary(dict(item, fields={"a": "unrelated"}), item, newer)
    with pytest.raises(DataQualityError):
        ledger.primary(dict(item, tests=dict(checks, previous_dispute=True)), item, newer)
