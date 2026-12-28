import pytest

from deepstock.data.store import DataQualityError


from datetime import datetime

from scripts import report_sec_periodic_joint_clocks as study


CUT = datetime.fromisoformat("2024-02-13T14:00:00+00:00")
CURRENT = dict(cik=12, url="q", accepted="2024-02-13T13:29:59+00:00", filed="2024-02-13",
               period="2023-12-31", form="10-Q")
RECEIPT = dict(url="q", observed_at="2026-12-26T03:00:00+00:00")
ANNUAL = dict(cik=12, url="k", accepted="2023-11-16T13:00:00+00:00", filed="2023-11-16",
              period="2023-09-30", form="10-K")
PRIOR = dict(receipt=dict(url="k", observed_at="2026-12-28T02:00:00+00:00"))


def test_earliest_is_not_observation():
    r = study.stamp(CURRENT, RECEIPT, CUT)
    assert r["possible"] and not r["arrived"]
    assert not study.stamp(dict(CURRENT, accepted="2024-02-13T13:30:00+00:00"), RECEIPT, CUT)["possible"]


def test_different_clock_for_next_filing_day():
    doc = dict(CURRENT, accepted="2024-02-12T23:00:00+00:00")
    r = study.stamp(doc, RECEIPT, CUT)
    assert r["possible"] and r["state"] == "late_next" and r["earliest"].startswith("2024-02-13T11:")


@pytest.mark.parametrize("new", [dict(url="k"), dict(observed_at="2024-01-01T12:00:00+00:00")])
def test_wrong_or_inverted_receipt(new):
    with pytest.raises(DataQualityError):
        study.stamp(CURRENT, dict(RECEIPT, **new), CUT)


def test_earlier_annual_obtained_after_quarterly():
    item = study.cited(CURRENT, ANNUAL, CUT, {"q": RECEIPT}, {"k": PRIOR})
    assert item["prior_to_q"] and not item["observed_by_q"] and not item["received_before_q_copy"]


@pytest.mark.parametrize("change", [dict(cik=13), dict(form="10-Q"), dict(period="2024-12-31"),
                                    dict(filed="2024-02-14"), dict(accepted=CURRENT["accepted"])])
def test_future_or_unrelated_annual(change):
    with pytest.raises(DataQualityError):
        study.cited(CURRENT, dict(ANNUAL, **change), CUT, {"q": RECEIPT}, {"k": PRIOR})


def test_missing_comparators_remain_in_denominator():
    item = dict(annuals=[], periodic=[], lag="no_current", possible=False, category=None, both=False, mapped=False,
                long_linked=False, combined=False, unqualified=False, all_possible=False, all_arrived=False,
                intersection=None)
    r = study.profile([item, item])
    assert r["events"] == 2 and not r["timely"] and r["lag"]["no_current"] == 2
