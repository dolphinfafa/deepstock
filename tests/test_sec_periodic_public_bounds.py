import pytest

from deepstock.data.store import DataQualityError


from datetime import datetime, timedelta

from scripts import report_sec_periodic_public_bounds as audit


BEGIN = datetime.fromisoformat("2024-03-12T11:40:00+00:00")
END = BEGIN+timedelta(minutes=1)


@pytest.mark.parametrize("seconds,label", [
    (-1, "periodic_first"), (0, "same_minute"), (1, "same_minute"), (59, "same_minute"),
    (60, "public_first"), (90, "public_first"),
])
def test_publication_minute_is_right_open(seconds, label):
    assert audit.relation(BEGIN, END, BEGIN+timedelta(seconds=seconds)) == label


@pytest.mark.parametrize("first,last,reference", [
    (BEGIN, BEGIN, BEGIN), (BEGIN, END+timedelta(seconds=1), BEGIN), (BEGIN, END, BEGIN.replace(tzinfo=None)),
    (BEGIN+timedelta(seconds=1), END+timedelta(seconds=1), BEGIN),
])
def test_invalid_precision_or_zone(first, last, reference):
    with pytest.raises(DataQualityError):
        audit.relation(first, last, reference)


def test_no_minute_does_not_imply_order():
    a = dict(current=True, kind="issuer", evidence="day", public_session="unknown", public_8k="unknown", h4=None)
    report = audit.profile([a])
    assert report["events"] == 1 and not report["periodic"] and not report["timed_current"]
    assert report["shortest"] is report["longest"] is None


def test_rows_with_earlier_session_remain_outside_original():
    r = dict(current=True, evidence="minute", kind="wire", public_8k="earlier", public_session="earlier",
             possible=False, relative="public_first", bound_at_release="public_first", before_public_cut=False,
             public_before_filing=True, same_session=False, quarterly=True, both=True, combined=True, joint=False, h4=None)
    groups = audit.counts(dict(records=[r]))
    assert groups["earlier"]["events"] == groups["combined"]["by_filing"] == 1
    assert groups["possible_combined"]["events"] == groups["combined"]["by_public"] == 0
