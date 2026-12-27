"""A timestamp on a notice is not the availability of a separate statement."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_markup_publication as audit
from scripts.report_sec_exhibit_only import token
from scripts.report_sec_periodic_coverage import read_tables


@pytest.fixture(scope="module")
def sources():
    documents, _ = audit.observations()
    terms = audit.verified(audit.DOCS / audit.FILE, audit.PUBLIC)
    times = audit.packet()["records"]
    calendar = audit.evidence()["records"]
    return terms, documents, times, calendar


def test_minutes_and_single_page_evidence_remain_distinct(sources):
    terms, documents, _, _ = sources
    assert len(terms) == 9
    original = [(int(v["index"]), v["form"]) for v in terms if not audit.source(v, documents[int(v["index"])])]
    assert original == [(34, "10-Q"), (139, "10-K"), (139, "10-Q")]


@pytest.mark.parametrize("number,field,wrong", [
    (0, "source", "https://www.example.org/notice"),
    (0, "reading", "wire"), (0, "publication_day", "2024-01-31"), (0, "clock_et", "16:06"),
    (1, "zone", "EDT"), (1, "reading", "wire"), (5, "reading", "syndicated"),
    (7, "source", "https://www.microsoft.com/en-us/Investor/earnings/FY-2024-Q2/press-release-webcast"),
    (8, "clock_source", "https://www.example.org/release"),
])
def test_disallow_inferred_dissemination_or_currency(number, field, wrong, sources):
    terms, documents, _, _ = sources
    row = dict(terms[number], **{field: wrong})
    with pytest.raises(DataQualityError):
        audit.source(row, documents[int(row["index"])])


def example(sources, n, eligible=True):
    terms, documents, times, calendar = sources
    row = terms[n]
    i, form = int(row["index"]), row["form"]
    _, original = read_tables()
    periods = {}
    for key, prefix in (("main", ""), ("prior", "prior_")):
        periods[key] = [dict(kind=k, form=form, end=row[prefix + "end"], amount=token(row[prefix + k]))
                        for k in ("basic", "diluted")] if row["reading"] != "split_sign" else []
    view = dict(end=row["end"], paired=True, **periods)
    event = dict(i=i, acceptance=original[i]["results_accepted_utc"], cik="1", accession=documents[i]["accession"],
                 checks={form: view})
    assessment = dict(i=i, form=form, cik=1, end=row["end"], before=row["prior_end"], strict=False,
                      sec=times[i]["sec"], possible=calendar[i]["possible"], joint=bool(calendar[i]["joint"]),
                      earlier="verified" if eligible else "amended", status="matched", eligible=eligible)
    return deepcopy([row, event, assessment, documents[i], times[i], calendar[i]])


def test_day_only_cannot_acquire_the_publication_minute_even_when_the_notice_is_early(sources):
    for n in (0, 6):
        values = audit.observation(*example(sources, n))
        assert values["signed"] and values["notice_joint"] and values["possible"]
        assert not values["timed_page"] and values["table_pair"] is None and values["table_joint"] is None


def test_keep_earlier_veto_and_strict_start_and_end_bounds(sources):
    item = audit.observation(*example(sources, 3, False))
    assert item["signed"] and item["timed_page"] and item["notice_joint"] == [4465, 4465]
    assert item["earlier"] == "amended" and item["table_pair"] is item["table_joint"] is None
    later = audit.observation(*example(sources, 1))
    assert later["table_pair"] == [58980, 59023] and later["table_joint"] is None


def test_split_signs_and_changed_raw_displays_are_never_extrapolated(sources):
    group = example(sources, 5, False)
    assert not audit.observation(*group)["signed"]
    group[0]["basic"] = "-0.79"
    with pytest.raises(DataQualityError):
        audit.observation(*group)
    group = example(sources, 8)
    group[0]["prior_basic"] = "1.47"
    with pytest.raises(DataQualityError):
        audit.observation(*group)
    group = example(sources, 0)
    group[5]["joint"][0] -= 1
    with pytest.raises(DataQualityError):
        audit.observation(*group)
