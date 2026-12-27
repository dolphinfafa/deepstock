"""Bind dates, roles, candidate counts and original terms without using later amounts."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_sign_files as cohort


def case():
    data = ["600100.SH", "20180930", "20181025", "1"*64, "20191022", "2"*64,
            "20191129", "interim", "20190930", "20191022", "original"]
    positions = dict(prior=["20181025", "1", "1"], intervening=["20190423", "1", "3"],
                     current=["20191022", "1", "4"], comparison=["20191022", "4", "2"])
    return dict(item=data, **{k: [[stamp, [[kind, digit*64]]]] for k, (stamp, kind, digit) in positions.items()})


def test_comparison_keeps_its_publication_clock():
    entry = cohort.attribution(case())
    assert entry["comparison"]["period"] == entry["current"]["period"] == "20190930"
    assert entry["interim"]["period"] == "20180930" and entry["annual"]["period"] == "20181231"
    assert entry["comparison"]["date"] == "20191022" and entry["comparison"]["kind"] == "4"
    assert entry["interim"]["amount"] != entry["comparison"]["amount"]


@pytest.mark.parametrize("mutation", ["same_day", "prior", "type", "calendar", "conflict", "annual", "reverse"])
def test_missing_or_misdated_active_cell(mutation):
    row = case()
    if mutation == "same_day":
        row["item"][6] = row["item"][4]
    if mutation == "prior":
        row["item"][1] = "20180630"
    if mutation == "type":
        row["comparison"][0][1][0][0] = "5"
    if mutation == "calendar":
        row["intervening"][0][0] = "20190229"
    if mutation == "conflict":
        row["current"][0][1].append(["1", "0"*64])
    if mutation == "annual":
        row["intervening"][0][0] = "20181231"
    if mutation == "reverse":
        row["prior"].insert(0, ["20191023", [["1", "3"*64]]])
    with pytest.raises(DataQualityError):
        cohort.attribution(row)


def test_no_sales_or_months_enter_selection_by_accident():
    with pytest.raises(DataQualityError):
        cohort.check_counts([])


def test_linked_does_not_select_annual_filing():
    row = case()
    docs = {}
    ref = {}
    entries = {}
    for name, dates in [("prior", ("20180930", "20181025")), ("current", ("20190930", "20191022"))]:
        period, stamp = dates
        path = "finalpage/" + ("2018-10-25/111.PDF" if name == "prior" else "2019-10-22/222.PDF")
        ref[path] = ["600100", period, stamp, "e"*64, "unmarked"]
        entries[name] = dict(own=[path], dates=[stamp])
    entries["comparison"] = entries["current"]
    source = dict(version=entries, prior="identity", current="match", later="other_no_before")
    out = cohort.bind(row, source, True, ref, docs)
    assert set(docs) == set(ref) and "originals" not in out["annual"]
    entries["prior"]["dates"].append("20191201")
    with pytest.raises(DataQualityError):
        cohort.bind(row, source, True, ref, {})
