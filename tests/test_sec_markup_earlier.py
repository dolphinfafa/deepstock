"""Supplementary EPS readings must retain both the pre-event and the retrospective vetoes."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_sec_markup_alignment import reconcile, summarize, support
from scripts.report_sec_markup_earlier import pin, proposed


def displays():
    def cells(end):
        return [dict(version="version", form="10-Q", table=3, end=end, amount=k, kind=k) for k in ("basic", "diluted")]

    main, prior = cells("2024-03-31"), cells("2023-03-31")
    original = dict(current="reader", paired=False, main=main, end="2024-03-31", current_check=["markup"] * 2)
    record = dict(original=pin(original), end=original["end"], current_check=deepcopy(original["current_check"]),
                  current="verified", earlier="verified", prior_eligible="located", strict=False,
                  positions_unchanged=True, evidence=dict(layout="width_row"),
                  main=deepcopy(main), prior=prior, result="confirmed", paired=True, table=3, version="version")
    root = dict(links={"version": dict(direct=True, visible=True)}, item=[True, True])
    return record, dict(checks={"10-Q": original}), root


def test_keep_supplementary_separate_and_check_each_direct_link():
    row, base, root = displays()
    linked = proposed(row, "10-Q", base, root)
    assert linked["visible"] and not linked["strict"]
    assert linked["latest"] == "2024-03-31" and linked["end"] == "2023-03-31"
    root["links"]["version"]["direct"] = False
    assert not proposed(row, "10-Q", base, root)["visible"]
    assert proposed(dict(row, paired=False, result="prior_timing_column"), "10-Q", base, root) is None


@pytest.mark.parametrize("field,value", [
    ("current", "amount"), ("earlier", "timing_column"), ("prior_eligible", "repeated"),
    ("positions_unchanged", False), ("evidence", dict(layout="other")), ("strict", True),
    ("end", "2024-03-30"), ("version", "other"), ("table", 5), ("result", "control"), ("paired", False),
    ("current_check", ["markup", "timing_column"]), ("original", "altered"),
])
def test_cannot_make_an_alternative_pair(field, value):
    row, base, root = displays()
    row[field] = value
    with pytest.raises(DataQualityError):
        proposed(row, "10-Q", base, root)


@pytest.mark.parametrize("field,value", [
    ("table", 4), ("version", "v2"), ("form", "10-K"), ("end", "2023-03-30"), ("kind", "basic"),
])
def test_mixed_earlier_display(field, value):
    row, base, root = displays()
    row["prior"][1][field] = value
    with pytest.raises(DataQualityError):
        proposed(row, "10-Q", base, root)


def test_earlier_evidence_must_be_unique_and_signed():
    row, base, root = displays()
    item = proposed(row, "10-Q", base, root)
    result = dict(item, status="verified", reasons=[], metadata={"status": "unique"},
                  values={k: "same" for k in item["values"]})
    reconcile(item, result)
    for change in [dict(status="other"), dict(end="2024-03-31"), dict(metadata={"status": "amended"}),
                   dict(values={}), dict(values={"basic": "same", "diluted": "different"}), dict(reasons=["issuer"])]:
        with pytest.raises(DataQualityError):
            reconcile(item, dict(result, **change))
    reconcile(item, dict(item, status="amended"))
    with pytest.raises(DataQualityError):
        reconcile(item, dict(item, status="verified"))


def test_need_same_fiscal_year_start_and_common_statement():
    now = dict(digest="new", start="2024-01-01", statement=[3, 5])
    copy = dict(digest="new", start="2023-01-01", statement=[3, 9])
    prior = dict(digest="old", start="2023-01-01", statement=[8])
    good = dict(current=now, copy=copy, prior=prior)
    assert support(good)["complete"] and support(good)["common"] == [3]
    for change in [dict(current=dict(now, start=None)), dict(copy=dict(copy, statement=[8])),
                   dict(prior=dict(prior, statement=[])), dict(copy=dict(copy, start="2023-01-02"))]:
        assert not support(dict(good, **change))["complete"]
    for change in [dict(prior=copy), dict(copy=prior)]:
        with pytest.raises(DataQualityError):
            support(dict(good, **change))


def test_match_and_timely_are_counted_independently_of_previous_vetoes():
    row = dict(i=34, cik=1, form="10-Q", status="matched", earlier="verified", links=True, previous_attachment=True,
               values={}, structure={"complete": True}, eligible=True, possible=True, joint=True)
    output = summarize([row, dict(row, i=55, earlier="amended", eligible=False),
                        dict(row, i=139, form="10-K", possible=False, joint=False)])
    assert output["events"] == 3 and output["status"]["matched"] == 3
    assert output["confirmed"] == [34, 139] and output["issuers"] == 1 and output["joint"] == output["possible"] == 1
