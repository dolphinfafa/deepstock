import pytest

from deepstock.data.store import DataQualityError


from scripts.report_sec_periodic_issuer_comparisons import indicators, overlap, pin, verify_note


def example():
    row = dict(cik="7084", form="10-Q/A", report_date="2023-06-30", primary_document="adm-20230630.htm",
               accession="0000007084-23-000033")
    old = dict(cik=7084, form="10-Q", accession="old", period=row["report_date"], accepted="2023-08-01T10:00:00+00:00")
    current = dict(old, accession="current", period="2024-06-30", accepted="2024-08-01T10:00:00+00:00")
    change = dict(source=pin(row), original=pin(old), cik=7084, accepted="2023-09-11T10:00:00+00:00")
    return row, change, old, current


def test_amendment_role_cannot_change_original():
    tag = verify_note(*example())
    assert tag["role"] == "tagging_item_5" and not tag["amended_text_substituted"]


@pytest.mark.parametrize("i,key,value", [(1, "source", "other"), (1, "accepted", "2024-08-01T10:00:00+00:00"),
                                          (1, "accepted", "2023-08-01T10:00:00+00:00"), (1, "cik", 3),
                                          (2, "period", "2022-12-31"), (3, "form", "10-K"),
                                          (0, "primary_document", "b"), (0, "cik", "3"), (0, "form", "10-K/A")])
def test_earlier_note_must_belong_to_same_pair(i, key, value):
    args = example()
    args[i][key] = value
    if i != 1:
        args[1].update(source=pin(args[0]), original=pin(args[2]))
    with pytest.raises(DataQualityError):
        verify_note(*args)


def test_quarterly_readings_are_separate():
    annual = dict(same=True, mdna=True, risk=True, both=True)
    change = dict(before=dict(annual, risk=False, both=False), new=annual)
    assert indicators("10-K", annual)["prior_both"]
    q = indicators("10-Q", change)
    assert not q["prior_both"] and q["both"]
    assert indicators("10-K", None) is None


def test_indicators_preserve_earlier_detection():
    base = dict(same=True, mdna=True, risk=True, both=True)
    with pytest.raises(DataQualityError):
        indicators("10-Q", dict(before=base, new=dict(base, risk=False, both=False)))


def test_overlapping_issuers_and_missing_pairs():
    a = dict(cik=3, form="10-Q", status={"both": True})
    data = [a, a, dict(a, form="10-K"), dict(a, cik=4), dict(a, cik=5, status=None)]
    assert overlap(data, "both") == dict(year=1, quarter=2, both=1, either=2, observed=3)
