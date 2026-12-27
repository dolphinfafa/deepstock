"""Reject copies from a different host, receipt version or coverage decision."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_printed_links import PAGES, PRECHECK, assignment, reconcile


def test_unverified_or_duplicated_supplements_cannot_be_applied():
    records = assignment()
    pre = dict(requests=records)
    packet = dict(host="quantitative", source=PAGES, earlier=PRECHECK, records=records, covers=records,
                  ledger=records)
    for wrong in (dict(host="server"), dict(covers={}), dict(source="other"), dict(earlier="other"), {}):
        with pytest.raises(DataQualityError):
            reconcile({}, pre, {}, packet | wrong)
    with pytest.raises(DataQualityError):
        reconcile({}, pre, records, packet)
