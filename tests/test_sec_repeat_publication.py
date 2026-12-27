"""Preserve prior exclusions when a separate public EPS display becomes available."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_repeat_publication as audit
from scripts.report_sec_exhibit_only import token


@pytest.fixture(scope="module")
def reference():
    pages, _ = audit.observations()
    issuer, distribution = audit.verified(audit.DOCS / audit.FILE, audit.PUBLIC)
    return issuer, pages[81], distribution, pages[124]


def columns(row, n):
    part = {}
    for title, prefix in (("main", ""), ("prior", "prior_")):
        part[title] = [dict(kind=k, form="10-Q", table=n, end=row[prefix + "end"],
                            amount=token(row[prefix + k])) for k in ("basic", "diluted")]
    return dict(**part, verdicts=[["verified" if n == 3 else "rejected", "verified"] for _ in range(2)])


def pdf_controls(reference):
    row, page = reference[:2]
    view = dict(**columns(row, 1), paired=True, end=row["end"])
    original = dict(i=81, accounting=True, additional=True, reading="split_sign", signed=False, joint=None,
                    both=False, clocks=dict(joint=[55765, 55765]), positions=audit.pin(view))
    return deepcopy([row, page, view, original])


def repeated_controls(reference):
    row, page = reference[2:]
    view = dict(accepted=True, strict=False, status="multiple", latest=row["end"], earlier=row["prior_end"],
                checks=[columns(row, 3), columns(row, 15)])
    earlier = dict(group="repeat", form="10-Q", status="verified", latest=row["end"], end=row["prior_end"],
                   visible=True, locations=2)
    detail = dict(form="10-Q", end=row["end"], before=row["prior_end"], status="matched",
                  values={k: dict(basic="same", diluted="same") for k in ("current", "prior", "copy")})
    proof = dict(i=124, single=True, item=True, shared=True, same_period=True, displayed=True,
                 checks=dict(direct=True, visible=True, tables=[3, 15], result=detail))
    return deepcopy([row, page, view, earlier, proof])


def test_one_undated_minute_and_two_locations_in_a_single_wire(reference):
    source = audit.separate_pdf(*pdf_controls(reference))
    assert source["signed"] and not source["timed"] and source["shared"] is source["joint"] is None
    assert audit.both_tables(*repeated_controls(reference)) == [3, 15]


@pytest.mark.parametrize("key,value", [
    ("zone", "EDT"), ("clock_et", "16:15"), ("clock_source", "https://example.com"),
    ("prior_basic", "0.04"), ("publication_day", "2024-05-07"), ("reading", "wire"),
])
def test_pdf_does_not_take_the_time_or_alter_the_sign(reference, key, value):
    row, *args = pdf_controls(reference)
    with pytest.raises(DataQualityError):
        audit.separate_pdf(dict(row, **{key: value}), *args)


@pytest.mark.parametrize("key,value", [
    ("prior_end", "2023-06-28"), ("prior_basic", "1.29"), ("prior_diluted", "1.30"),
    ("basic", "3.84"), ("diluted", "3.82"), ("clock_et", "06:39"), ("zone", "EST"),
    ("form", "10-K"), ("source", "https://example.org"),
])
def test_separate_quarter_year_to_date_and_issuer_clocks(reference, key, value):
    row, *args = repeated_controls(reference)
    with pytest.raises(DataQualityError):
        audit.both_tables(dict(row, **{key: value}), *args)


@pytest.mark.parametrize("changed", ["extra", "table", "markup", "links", "amount", "prior", "copy", "statement"])
def test_both_physical_displays_and_their_history_are_required(reference, changed):
    row, page, view, earlier, proof = repeated_controls(reference)
    last = view["checks"][1]
    if changed == "extra":
        view["checks"].append(deepcopy(last))
    if changed == "table":
        view["checks"][1] = columns(row, 3)
    if changed == "markup":
        last["verdicts"][0][1] = "absent"
    if changed == "amount":
        last["main"][0]["amount"] = token("1.18")
    if changed == "links":
        proof["checks"]["direct"] = False
    if changed == "prior":
        earlier["status"] = "ambiguous"
    if changed == "copy":
        proof["checks"]["result"]["values"]["copy"]["basic"] = "different"
    if changed == "statement":
        proof["same_period"] = False
    with pytest.raises(DataQualityError):
        audit.both_tables(row, page, view, earlier, proof)
