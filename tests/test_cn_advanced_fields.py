from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_advanced_fields as f

TOKEN = "a" * 64
OTHER = "b" * 64
NAME = "c" * 64
CODE = "000001"
FIRST = "finalpage/2018-04-01/1.PDF"
SECOND = "finalpage/2018-04-12/2.PDF"
LATER = "finalpage/2018-04-30/3.PDF"


def reading(period="20171231", identity="direct", code=CODE):
    annual = period.endswith("1231")
    cells = [[3, 5, "statement", TOKEN]] if annual else [[3, 5, "statement_pair", TOKEN, OTHER, None]]
    return dict(code=code, period=period, source=OTHER, status=identity, pages=5, complete=True, name=NAME,
                common=[r[:1] + r[2:] for r in cells], pdfium=dict(cells=deepcopy(cells)),
                pypdf=dict(cells=deepcopy(cells)), conflict=[False] if annual else [False, False, False])


def titles(documents):
    return {k: [r["code"], r["period"], k[10:20].replace("-", ""), "unmarked", 1] for k, r in documents.items()}


def test_match_requires_common_page_and_reconciles_nonshared_conflicts():
    current = reading("20170930")
    assert f.positions(current) == dict(value=TOKEN, pages=[3], layouts=["statement_pair"], warnings=[])
    other = current["pdfium"]["cells"][0].copy()
    other[0] = 5
    other[4] = NAME
    current["pdfium"]["cells"].append(other)
    with pytest.raises(DataQualityError):
        f.positions(current)
    current["conflict"][1] = True
    assert f.positions(current)["warnings"] == ["competing_values"]
    current["pypdf"]["cells"][0][0] = 2
    with pytest.raises(DataQualityError):
        f.positions(current)
    current["common"] = []
    assert f.positions(current)["warnings"] == ["competing_values", "no_shared_column"]


@pytest.mark.parametrize("column,invalid", [(0, 0), (0, 6), (1, -2), (2, "q3"), (3, "12.00")])
def test_locations_and_labels_must_be_valid_even_outside_the_intersection(column, invalid):
    r = reading()
    extra = r["pdfium"]["cells"][0].copy()
    extra[column] = invalid
    r["pdfium"]["cells"].append(extra)
    with pytest.raises(DataQualityError):
        f.positions(r)


def test_four_quarter_warning_blocks_a_clean_annual_reading():
    r = dict(reading(), checked_sum=True, balanced=False)
    papers = f.documents({FIRST: r}, titles({FIRST: r}))
    assert f.assess([FIRST], papers, TOKEN)["status"] == "quarter_warning"
    assert not f.assess([FIRST], papers, TOKEN)["different"]
    assert f.assess([FIRST], papers, OTHER)["different"]


def test_issuer_link_requires_earlier_publication_earlier_period_and_unmarked_direct_source():
    terms = {FIRST: reading("20170930"), SECOND: reading(identity="name_only"),
             LATER: reading("20180331", "name_only")}
    refs = titles(terms)
    papers = f.documents(terms, refs)
    assert papers[SECOND]["status"] == "earlier"
    assert papers[LATER]["anchors"] == [FIRST]
    for status in ("cancelled", "qualified", "revised"):
        refs[FIRST][3] = status
        assert f.documents(terms, refs)[SECOND]["status"] == "name_only"
    for issue in (reading(), reading("20170930", code="000002"), dict(reading("20170930"), name=TOKEN)):
        other = {FIRST: issue, SECOND: terms[SECOND]}
        assert f.documents(other, titles(other))[SECOND]["status"] == "name_only"
    later = {FIRST: terms[SECOND], SECOND: terms[FIRST]}
    assert f.documents(later, titles(later))[FIRST]["status"] == "name_only"


def test_asof_requires_exact_identity_and_separates_the_two_real_days():
    versions = {FIRST: reading(), SECOND: reading(), LATER: reading()}
    papers = f.documents(versions, titles(versions))
    papers[SECOND]["value"] = OTHER
    head = ("000001.SZ", "20180430", "current")
    detail = ["20171231", "20180401", TOKEN, "newer", [FIRST, SECOND]]
    checks = f.dated_role(*head, detail, papers)
    assert checks["first"]["status"] == checks["exact"]["status"] == "same"
    assert checks["latest"]["status"] == "different"
    for changed in (detail[:4] + [[FIRST, LATER]], detail[:4] + [[FIRST, FIRST]],
                    detail[:3] + ["sole", [FIRST, SECOND]], [detail[0], head[1], *detail[2:]]):
        with pytest.raises(DataQualityError):
            f.dated_role(*head, changed, papers)
    with pytest.raises(DataQualityError):
        f.dated_role("000002.SZ", *head[1:], detail, papers)


def test_missing_and_ties_cannot_be_resolved_from_a_matching_digest():
    other = FIRST.replace("1.PDF", "4.PDF")
    versions = {FIRST: reading(), other: reading()}
    papers = f.documents(versions, titles(versions))
    assert f.assess([], papers, TOKEN)["status"] == "missing"
    assert f.assess([FIRST, other], papers, TOKEN)["status"] == "tie"
    papers[FIRST]["status"] = "uncertain_period"
    assert f.assess([FIRST], papers, TOKEN)["status"] == "identity"


def test_a_note_after_the_cutoff_does_not_affect_an_earlier_month():
    record = ["000001.SZ", "20180430", "advanced_period", NAME, "all_sole",
              {"current": ["20171231", "20180401", TOKEN, "sole", [FIRST]]}]
    info = dict(code=record[0], cutoff=record[1], history=record[2], state=NAME,
                group=record[4], warning=None, difference="opposite")
    papers = f.documents({FIRST: reading()}, titles({FIRST: reading()}))
    notes = {(CODE, "20171231"): ["20180430", "20180501"]}
    assert f.month(record, info, papers, notes)["unmarked"]
    notes[CODE, "20171231"].append("20180429")
    flagged = f.month(record, info, papers, notes)
    assert flagged["exact"] and not flagged["unmarked"] and flagged["notice"]
    assert not f.month(record, dict(info, warning="ambiguous"), papers, {})["unmarked"]
    dual = f.caution_dates({"x": ["002575", "20190630", "20200623", "note", 1]})
    assert dual["002575", "20190930"] == ["20200623"]


def test_missing_annual_cannot_be_replaced_by_matching_interims():
    data = {FIRST: reading("20170331"), SECOND: reading("20180331")}
    parts = dict(current=["20180331", "20180412", TOKEN, "sole", [SECOND]],
                 interim=["20170331", "20180401", TOKEN, "sole", [FIRST]])
    record = ["000001.SZ", "20180430", "new_gap", NAME, "missing_annual", parts]
    info = dict(code=record[0], cutoff=record[1], history=record[2], state=NAME,
                group=record[4], warning=None, difference="new_gap")
    papers = f.documents(data, titles(data))
    row = f.month(record, info, papers, {})
    assert not any(row[k] for k in ("first", "latest", "exact", "repeats", "unmarked"))
    with pytest.raises(DataQualityError):
        f.month(record, dict(info, cutoff="20180531"), papers, {})


def test_prior_reference_cannot_use_a_comparative_or_later_day():
    papers = {FIRST: dict(digest=OTHER)}
    fact = dict(code="000001.SZ", period="20171231", published="20180401", token=TOKEN,
                citations=[dict(path=FIRST, issued="20180401", digest=OTHER, pages=[3, 15])])
    data = dict(records=[dict(evidence=NAME)], references={NAME: ["review", {"current": fact}]})
    ledger = titles({FIRST: reading()})
    assert f.earlier_evidence(data, ledger, papers) == {FIRST: {(TOKEN, (3, 15))}}
    fact["period"] = "20161231"
    assert not f.earlier_evidence(data, ledger, papers)
    fact.update(period="20171231", published="20180330")
    assert not f.earlier_evidence(data, ledger, papers)
    fact.update(published="20180401")
    fact["citations"][0]["pages"] = [3, 3]
    assert not f.earlier_evidence(data, ledger, papers)
    fact["citations"][0]["digest"] = TOKEN
    with pytest.raises(DataQualityError):
        f.earlier_evidence(data, ledger, papers)
