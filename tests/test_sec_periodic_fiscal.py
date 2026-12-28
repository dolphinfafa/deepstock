"""Exercise fiscal contexts and retain differences between dates and company labels."""
import pytest

from deepstock.data.store import DataQualityError

from scripts.report_sec_periodic_fiscal import compare, inspect, pairs_table


ROW = dict(form="10-Q", period="2024-03-31", cik=10, filed="2024-05-03", accepted="2024-05-03T13:30:00+00:00")
PRIOR = dict(ROW, period="2023-03-31", filed="2023-05-04", accepted="2023-05-04T14:00:00+00:00")


def fixture(extra=""):
    return f"""<html xmlns:ix="http://www.xbrl.org/2013/inlineXBRL" xmlns:d="http://xbrl.sec.gov/dei/2024"
        xmlns:x="http://www.xbrl.org/2003/instance"
        xmlns:t="http://www.xbrl.org/inlineXBRL/transformation/2022-02-16">
        <x:context id="a"><x:entity><x:identifier scheme="http://www.sec.gov/CIK">10</x:identifier></x:entity>
        <x:period><x:startDate>2024-01-01</x:startDate><x:endDate>2024-03-31</x:endDate></x:period></x:context>
        <ix:hidden><ix:nonNumeric name="d:DocumentFiscalYearFocus" contextRef="a">2024</ix:nonNumeric>
        <ix:nonNumeric name="d:DocumentFiscalPeriodFocus" contextRef="a">Q1</ix:nonNumeric>
        <ix:nonNumeric name="d:EntityCentralIndexKey" contextRef="a">0000000010</ix:nonNumeric>
        <ix:nonNumeric name="d:AmendmentFlag" contextRef="a" format="t:fixed-false">no</ix:nonNumeric></ix:hidden>
        <ix:nonNumeric name="d:DocumentType" contextRef="a">10-Q</ix:nonNumeric>
        <ix:nonNumeric name="d:DocumentPeriodEndDate" contextRef="a"
           format="t:date-monthname-day-year-en">March 31, 2024</ix:nonNumeric>{extra}</html>"""


def test_identical_and_conflicting_repeats():
    new = '<ix:nonNumeric name="d:DocumentFiscalYearFocus" contextRef="a">2024</ix:nonNumeric>'
    result = inspect(fixture(new), ROW)
    assert result["status"] == "common" and result["days"] == 91
    assert result["year"] == 2024 and result["quarter"] == "Q1" and result["repeated"] == 1
    assert result["hidden"]["year"] == 1 and result["retained"]["year"] == 2
    assert inspect(fixture(new.replace("2024", "2022")), ROW)["status"] == "competing"


@pytest.mark.parametrize("old,new,status", [
    ("dei/2024", "dei/2032", "missing"), ("Q1", "Q4", "designation"),
    ("2024-03-31", "2024-03-30", "missing"), (">2024</", ">24</", "unreadable"),
    ("0000000010", "0000000011", "identity_or_amendment"),
    ("March 31", "March 30", "identity_or_amendment"), ("t:fixed-false", "t:fixed-true", "unreadable"),
    ("<x:period>", "<x:scenario/><x:period>", "missing"),
    ("</x:identifier>", "</x:identifier><x:segment/>", "missing"),
    ('name="d:DocumentType"', 'name="d:DocumentType" continuedAt="id3"', "unreadable"),
])
def test_reject_wrong_form_taxonomy_date_or_context(old, new, status):
    assert inspect(fixture().replace(old, new), ROW)["status"] == status


def test_no_merging_two_contexts():
    xml = fixture()
    context = xml[xml.index("<x:context"):xml.index("</x:context>")+12].replace('id="a"', 'id="b"')
    source = fixture(context).replace('DocumentType" contextRef="a"', 'DocumentType" contextRef="b"')
    assert inspect(source, ROW)["status"] == "duration"


def test_missing_context_and_sealed_external_entities():
    doc = fixture().replace('contextRef="a"', 'contextRef="gone"')
    assert inspect(doc, ROW)["skipped"] == {"missing_context": 6}
    with pytest.raises(DataQualityError):
        inspect("<!DOCTYPE html>"+fixture(), ROW)


def test_one_year_step_and_other_gaps_are_separate():
    a = inspect(fixture(), ROW)
    b = dict(a, year=2023, days=90)
    result = compare(ROW, PRIOR, a, b)
    assert result["status"] == "matched" and result["gap"] == 366 and result["length_step"] == 1
    for old in (dict(b, year=2022), dict(b, quarter="Q2")):
        assert compare(ROW, PRIOR, a, old)["status"] == "conflict"
    assert compare(ROW, PRIOR, a, {"status": "missing"})["status"] == "unresolved"
    with pytest.raises(DataQualityError):
        compare(ROW, dict(PRIOR, cik=11), a, b)
    with pytest.raises(DataQualityError):
        compare(ROW, dict(PRIOR, accepted=ROW["accepted"]), a, b)


def test_scope_retains_unpaired_observations():
    pairs = [dict(current=None, candidates=[]), dict(current=ROW, candidates=[])]
    assert [v["status"] for v in pairs_table(pairs, {}, {}, {})] == ["no_current", "no_pair"]


def test_2021_taxonomy_recovered_only_on_explicit_replay():
    old = fixture().replace("dei/2024", "dei/2021")
    assert inspect(old, ROW)["skipped"] == {"unsupported_namespace": 6}
    revised = inspect(old, ROW, include_dei_2021=True)
    assert revised["status"] == "common" and revised["year"] == 2024 and revised["quarter"] == "Q1"
    assert inspect(old, ROW)["status"] == "missing"
    with pytest.raises(DataQualityError):
        inspect(old, ROW, include_dei_2021="yes")


@pytest.mark.parametrize("namespace", ["dei/2021q1", "dei/20211", "other/2021"])
def test_no_inference_from_namespace_year(namespace):
    source = fixture().replace("dei/2024", namespace)
    assert inspect(source, ROW, include_dei_2021=True)["status"] == "missing"


def test_legacy_issuer_gate_is_unchanged():
    source = fixture().replace("dei/2024", "dei/2021").replace("0000000010", "0000000019")
    assert inspect(source, ROW, include_dei_2021=True)["status"] == "identity_or_amendment"
