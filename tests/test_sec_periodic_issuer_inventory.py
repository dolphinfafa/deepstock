import pytest

from deepstock.data.store import DataQualityError

from scripts import report_sec_periodic_issuer_inventory as study


@pytest.fixture(scope="module")
def slots():
    return study.calendar()


def issue(accepted="2024-02-29T13:29:59+00:00", filed="2024-02-29"):
    return dict(cik=7, accession="a", form="10-K", filed=filed, period="2023-12-31", accepted=accepted, url="z")


def prior(delta=0):
    return dict(issue(), accession="b"+str(delta), filed="2023-02-01", accepted="2023-02-01T14:00:00+00:00",
                period="2022-12-"+str(31-delta))


def test_month_end_conservatism(slots):
    assert study.month_bound(slots, issue())["first"] == 2
    assert study.month_bound(slots, issue("2024-02-29T13:30:00+00:00"))["first"] == 3
    assert study.month_bound(slots, issue("2024-12-31T13:30:00+00:00", "2024-12-31"))["first"] is None
    with pytest.raises(DataQualityError):
        study.month_bound(slots, issue("2025-01-02T11:35:00+00:00", "2025-01-02"))


def test_peers_without_event_and_multiple_peers(slots):
    current = issue()
    for peers, status in (([], "none"), ([prior()], "one"), ([prior(), prior(1)], "multiple")):
        row = study.examine(slots, current, peers, None, linked_issuer=True)
        assert row["status"] == status and not row["linked"] and "index" not in row
        assert len(row["older"]) == len(peers)


def test_no_cross_form_or_issuer(slots):
    peers = [dict(prior(), form="10-Q"), dict(prior(), cik=9), dict(prior(), filed="2024-03-01")]
    assert study.examine(slots, issue(), peers, None, linked_issuer=False)["status"] == "none"


def test_match_to_original_text_and_date(slots):
    current = issue()
    event = dict(index=0, current=current, candidates=[prior()])
    entry = dict(index=0, cik="7", reports=2, current=study.pin(current), available={"first": 2}, month=2,
                 lower=study.month_bound(slots, current)["limit"])
    section = dict(index=0, cik="7", reports=2, current=entry["current"], first=2,
                   same=True, single_match=True, flags={"both_linked": True})
    links = study.linked_records([event], [entry], [section])
    row = study.examine(slots, current, [prior()], links[7, "a"], linked_issuer=True)
    assert row["linked"] and row["same_match"] and row["linked_text"]
    with pytest.raises(DataQualityError):
        study.examine(slots, current, [prior(1)], links[7, "a"], linked_issuer=True)
    with pytest.raises(DataQualityError):
        study.linked_records([event]*2, [entry]*2, [section]*2)
    with pytest.raises(DataQualityError):
        study.linked_records([event], [dict(entry, current="x")], [section])


def test_shared_accession_and_issuer_collisions(slots):
    item = study.examine(slots, issue(), [prior()], None, linked_issuer=False)
    counts = study.profile([item, dict(item, cik=8), dict(item, accession="other"), dict(item, first=None, cik=3)])
    assert counts["issuers"] == 3 and counts["shared"] == counts["repeated"] == 1
    assert counts["one_by_end"] == 3 and counts["issuer_months"] == 2 and sum(counts["first"]) == 3
