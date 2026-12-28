import pytest

from deepstock.data.store import DataQualityError


from scripts.report_sec_periodic_amendment_scope import LATER, occurrence, pin, stats


def inputs(acc="0000007084-24-000051"):
    kind, cik, file, _ = LATER[acc]
    original = dict(cik=cik, period="2023-12-31", accession="original", accepted="2024-01-31T12:03:00+00:00",
                    form=kind[:-2])
    item = dict(cik=str(cik), form=kind, primary_document=file, report_date=original["period"], accession=acc)
    change = dict(accepted="2024-11-18T16:21:15+00:00", original=pin(original), cik=cik, source=pin(item))
    link = dict(source=pin(change), position=0, before_current=False)
    event = dict(keys=[pin(original)], form=kind[:-2], cik=cik, status={"both": False}, earlier=[])
    return event, link, change, original, dict(original), item


@pytest.mark.parametrize("acc", LATER)
def test_only_explicit_amendments_count(acc):
    row = occurrence(*inputs(acc))
    assert row["explicit_mdna"] == (row["cik"] in (7084, 1393612))
    assert row["explicit_risk"] == (row["cik"] == 7084 or row["cik"] == 1393612 and row["form"] == "10-K/A")
    assert not row["amended_text_substituted"] and not row["before"]


@pytest.mark.parametrize("pos,key,wrong", [(0, "cik", 7), (1, "position", 1), (1, "before_current", True),
                                            (2, "accepted", "2024-01-31T12:03:00+00:00"), (3, "form", "10-Q"),
                                            (5, "report_date", "2022-12-31"), (5, "primary_document", "unmatched"),
                                            (5, "accession", "0000007084-23-000033"), (5, "cik", "4")])
def test_clock_form_and_manifest_must_match(pos, key, wrong):
    args = inputs()
    args[pos][key] = wrong
    args[2]["source"] = pin(args[5])
    args[1]["source"] = pin(args[2])
    with pytest.raises(DataQualityError):
        occurrence(*args)


def test_issuer_count_is_distinct_from_accessions():
    data = [occurrence(*inputs(acc)) for acc in LATER]
    tally = stats(dict(records=data, unlinked=[]))
    assert tally["later"]["issuers"] == 8 and tally["later"]["notes"] == 12
    assert tally["later"]["risk"] == 4 and tally["later"]["mdna"] == 6
