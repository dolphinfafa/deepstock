"""Verify the signed rows and timing rules independently of private receipts."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_spacing_publication as audit
from scripts.report_sec_exhibit_only import token
from scripts.report_sec_periodic_coverage import read_tables


@pytest.fixture(scope="module")
def sources():
    pages, _ = audit.observations()
    _, issued = read_tables()
    rows = audit.verified(audit.DOCS / audit.FILE, audit.PUBLIC)
    assert [int(r["index"]) for r in rows] == audit.INDICES
    return ({int(r["index"]): r for r in rows}, pages, issued,
            audit.packet()["records"], audit.evidence()["records"])


def example(sources, i):
    items, pages, issued, initial, later = sources
    row = items[i]
    view = dict(end=row["end"], paired=True)
    for section, prefix in (("main", ""), ("prior", "prior_")):
        view[section] = [dict(kind=k, form=row["form"], end=row[prefix + "end"],
                              amount=token(row[prefix + k] or "0.23")) for k in ("basic", "diluted")]
    event = dict(i=i, accession=pages[i]["accession"], acceptance=issued[i]["results_accepted_utc"])
    check = dict(i=i, sec=initial[i]["sec"], timing=later[i]["possible"], joint=bool(later[i]["joint"]))
    return deepcopy([row, pages[i], view, event, check, initial[i], later[i]])


def test_publication_minute_and_complete_table_are_separate(sources):
    signed, possible, joint = [], [], {}
    for i in audit.INDICES:
        row, page, view, event, check, base, filing = example(sources, i)
        ok = audit.authorize(row, page, view)
        if ok:
            signed.append(i)
        window = audit.dates(i, event, check, row, page, base, filing)
        if window["joint"]:
            possible.append(i)
            if ok:
                joint[i] = window["joint"]
    assert signed == [1, 52, 65, 66, 79, 80, 92, 97, 108, 143]
    assert possible == [65, 81] and joint == {65: [10800, 10800]}


@pytest.mark.parametrize("i,key,value", [
    (1, "form", "10-Q"), (28, "basic", "-0.12"), (75, "prior_basic", "0.21"), (81, "diluted", "0.23"),
    (81, "reading", "syndicated"), (65, "reading", "wire"), (65, "zone", "EST"),
    (65, "clock_et", "16:00"), (65, "publication_day", "2024-04-26"), (65, "end", "2024-03-31"),
    (65, "prior_end", "2023-03-31"), (65, "source", "https://example.org"),
    (65, "clock_source", "https://example.org"), (65, "basic", "0.09"), (65, "prior_diluted", "0.66"),
])
def test_do_not_infer_alternate_sign_form_page_or_minute(sources, i, key, value):
    row, page, view, *_ = example(sources, i)
    with pytest.raises(DataQualityError):
        audit.authorize(dict(row, **{key: value}), page, view)


@pytest.mark.parametrize("field", ["periodic", "initial", "joint", "possible"])
def test_filing_day_and_earlier_calculations_must_agree(sources, field):
    row, page, _, event, check, base, filing = example(sources, 65)
    filing[field] = {"periodic": [10801, 10801], "initial": "other", "joint": None, "possible": False}[field]
    with pytest.raises(DataQualityError):
        audit.dates(65, event, check, row, page, base, filing)


def test_unavailable_pair_must_be_the_existing_exception():
    values = [None, None, dict(current=None, candidates=[]), dict(status="unavailable"),
              dict(i=92), None, dict(status="no_report"), None, None]
    assert audit.filings(*values) == dict(complete=False, available=False)
    values[4] = dict(i=81)
    with pytest.raises(DataQualityError):
        audit.filings(*values)


def test_amendments_remain_visible_and_later_editions_cannot_replace_the_original():
    search = dict(source="spacing", form="10-Q", amendments=[], originals=[])
    when = "2024-05-07T13:00:00+00:00"
    record = dict(i=81, anchor=dict(accession="abc"), cutoff=when, non_reliance=[{}], same_day_item=[],
                  searches=[dict(search, role="current", end="2024-03-31", amendments=["edited"]),
                            dict(search, role="prior", end="2023-03-31", originals=["original"])])
    term = dict(form="10-Q", latest="2024-03-31", end="2023-03-31",
                metadata=dict(amendments=[], originals=[dict(accession="original")]))
    filing = dict(i=81, accession="abc")
    found = audit.calendar(record, filing, term, when)
    assert found["amended"] == ["current"] and found["notice"] == 1
    record["searches"][1]["originals"] = ["edited"]
    with pytest.raises(DataQualityError):
        audit.calendar(record, filing, term, when)
