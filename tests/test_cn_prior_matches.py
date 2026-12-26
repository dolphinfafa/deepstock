"""Synthetic dates, competing update flags, issuer links and same-source requirements."""
from datetime import datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_prior_receipts as forms
from scripts import report_cn_prior_matches as m
from scripts.report_cn_correction_evidence import amount

BEFORE, AFTER, NOW, THIRD = (amount(n) for n in (-1100, 1300, 999, -1101))
BOTH = [["0", "20191020", AFTER], ["1", "20191020", BEFORE]]


def doc(*cells, status="direct", name="firm", period="20190930", code="000001"):
    return dict(conflict=[False] * 3, complete=True, common=list(cells), status=status, name=name,
                period=period, code=code)


def data():
    readings = {"a": doc([3, "summary", BEFORE, None, None]),
                "b": doc([1, "explicit_before_first", NOW, AFTER, BEFORE])}
    identities = {k: dict(title="unmarked", name="firm", status="direct") for k in readings}
    return readings, identities


def test_which_flag_matches_is_distinct_from_dated_reading():
    readings, identities = data()
    e = m.evidence(["b"], readings, identities, NOW, BEFORE, BOTH)
    assert e["state"] == "other_explicit" and (e["match"], e["before"]) == ("0", "1")
    assert m.evidence(["b"], readings, identities, NOW, BEFORE, BOTH[::-1]) == e
    assert m.indicator([BOTH[0], ["1", "20191020", AFTER]], AFTER) == "0+1"
    assert m.indicator([["1", "20191020", "!"]], "!") == "none"
    readings["b"] = doc([1, "pair", NOW, BEFORE, None])
    assert m.evidence(["b"], readings, identities, NOW, BEFORE, BOTH)["state"] == "earlier_candidate"
    assert m.evidence(["b"], readings, identities, NOW, BEFORE, BOTH[:1])["state"] == "earlier_only"
    readings["b"] = doc([1, "explicit", NOW, AFTER, THIRD])
    wrong = m.evidence(["b"], readings, identities, NOW, BEFORE, BOTH)
    assert wrong["state"] == "other_different_before" and not wrong["compatible"]


def test_one_row_is_required_even_when_all_three_amounts_exist():
    readings, identities = data()
    readings["b"] = doc([1, "single", NOW, None, None], [2, "pair", THIRD, AFTER, None])
    assert m.evidence(["b"], readings, identities, NOW, BEFORE, BOTH)["state"] == "no_comparison"
    assert m.term(["b"], readings, identities, THIRD) == "match"
    readings["b"]["conflict"][0] = True
    assert m.term(["b"], readings, identities, NOW, strict=False) == "conflicting_fields"


@pytest.mark.parametrize("case", ["absent", "tie", "cancelled", "reader_error", "identity",
                                 "no_common_field", "conflicting_fields"])
def test_unresolved_cases_fail_without_changing_other_terms(case):
    readings, identities = data()
    selected = ["b"]
    if case == "absent":
        selected = []
    if case == "tie":
        selected = ["a", "b"]
    if case == "cancelled":
        identities["b"]["title"] = case
    if case == "reader_error":
        readings["b"]["complete"] = False
    if case == "identity":
        identities["b"]["status"] = "name_only"
    if case == "no_common_field":
        readings["b"]["common"] = []
    if case == "conflicting_fields":
        readings["b"]["conflict"][2] = True
    assert m.term(selected, readings, identities, NOW) == case
    assert m.term(["a"], readings, identities, BEFORE) == "match"
    relaxed = m.term(selected, readings, identities, NOW, strict=False)
    assert relaxed == ("match" if case == "identity" else case)


def test_earlier_anchor_requires_code_organization_legal_name_both_clocks_and_distinct_period():
    entries, records = {}, {}

    def add(i, date, period, *, printed=True, org="o", name="firm", title="report"):
        path = f"finalpage/{date}/{i}.PDF"
        local = datetime.fromisoformat(date).replace(tzinfo=timezone(timedelta(hours=8)))
        entries[path] = [period, ["000001", path, title, int(local.timestamp() * 1000), 125, org]]
        records[path] = doc(status="direct" if printed else "name_only", name=name, period=period)
        return path

    paper = add(1, "2019-10-29", "20190930", printed=False)
    add(2, "2019-10-29", "20190331")
    add(3, "2019-10-30", "20190331")
    add(4, "2019-10-10", "20190930")
    add(5, "2019-08-10", "20190630", org="other")
    add(6, "2019-08-10", "20190630", name="other")
    add(7, "2019-08-10", "20190630", printed=False)
    add(8, "2019-04-09", "20190331", title="\u5df2\u53d6\u6d88")
    assert forms.identities(entries, records)[0][paper]["status"] == "name_only"
    prior = add(9, "2018-10-30", "20180930")
    assert forms.identities(entries, records)[0][paper]["supports"] == [prior]
    records[prior]["complete"] = False
    assert not forms.identities(entries, records)[0][paper]["supports"]
    records[prior]["code"] = "000002"
    with pytest.raises(DataQualityError):
        forms.identities(entries, records)


def test_proof_on_a_different_day_remains_a_separate_control():
    readings, identities = data()
    readings["c"] = readings["b"]
    identities["c"] = identities["b"]
    r = dict(item=["000001.SZ", "20180930", "20181016", BEFORE, "20191020", "?", "20191130",
                   "interim", "20190930", "20191028", "prior_gap"],
             current=[["20191028", [["1", NOW], ["5", NOW]]]], marks=BOTH,
             attributes=dict(annual_dates="single_day", state="includes_prior", flags="0+1",
                             clock="earlier", matches_original="1"))
    public = {("000001", "20180930"): {"20181016": ["a"]},
              ("000001", "20190930"): {"20191020": ["b"], "20191028": ["c"], "20191130": ["future"]}}
    got = m.observation(r, public, readings, identities)
    assert got["own"] == "different_publications" and got["updated"] and not got["supported"]
    assert got["version"]["current"]["latest"] == ["c"]
    assert got["first"] == got["latest"] == "other_explicit"
    r["item"][4] = "20191028"
    got = m.observation(r, public, readings, identities)
    assert got["explicit"] and got["printed_both"] and got["flag"] == "0" and got["same_legal"]
    identities["c"] = dict(identities["c"], name="other")
    got = m.observation(r, public, readings, identities)
    assert got["names"] == "different" and not got["explicit_same_legal"]
