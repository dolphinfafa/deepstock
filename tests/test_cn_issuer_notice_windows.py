"""Notice search intervals use strictly earlier dates and do not designate an effective date."""
from datetime import date

import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_issuer_notice_windows import intervals, stamps

SUBJECT = dict(code="000123", organization="o", day="20141031")


def test_dated_leads_are_clipped_and_current_or_later_records_excluded():
    evidence, days = stamps(SUBJECT, [dict(start_date="20141031", ann_date="20141020"),
                                     dict(start_date="20140827", ann_date="20141031"),
                                     dict(start_date="20140620", ann_date="20140611")])
    assert len(evidence) == 2 and len(days) == 31 + 15 + 24
    assert date.fromordinal(max(days)).isoformat() == "2014-10-30"
    assert min(days) == date(2014, 6, 4).toordinal()


def test_overlapping_windows_do_not_duplicate_issuer_dates():
    subjects = {"p": SUBJECT, "q": dict(SUBJECT, day="20141025")}
    _, retained, targets = intervals(subjects, {"000123": []})
    assert targets == [["000123", "o", "20140924", "20141030"]]
    assert retained["q"] == [["20140924", "20141024"]]
    with pytest.raises(DataQualityError):
        intervals({"p": SUBJECT, "q": dict(SUBJECT, organization="other")}, {"000123": []})
