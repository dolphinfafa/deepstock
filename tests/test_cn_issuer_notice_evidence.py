"""Do not substitute a change notice for an uncertain, unprinted or conflicting issuer."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_issuer_notice_evidence import effective, examine, known


ISSUER = dict(code="000123", organization="i", company="target", day="20141031", period="20140930",
              status="unmarked")
SPANS = [["20141001", "20141030"]]
KEY = "1200288768.PDF"
NOTICE = dict(printed=True, registration=True, licence=True, declared="target", name="old",
              agreed=dict(dates=["20141013"]))


def analyze(*names, date="20141010", notice=NOTICE, issuer=ISSUER, other=False):
    files, readings, ordinary = {}, {}, []
    for i, name in enumerate(names):
        key = str(i)
        ordinary.append(key)
        files[key] = dict(ISSUER, day=date, name_change=False)
        readings[key] = dict(printed=bool(name), name=name)
    if notice:
        files[KEY] = dict(ISSUER, day="20141013", name_change=True)
        readings[KEY] = notice
    aliases = {"target": {("000123", "i")}}
    if other:
        aliases["target"].add(("000124", "j"))
    return examine(issuer, SPANS, date if names else None, ordinary, files, readings, aliases)


def test_headings_require_unanimous_ties_and_independent_prior_issuer():
    assert analyze("target", "target", notice=None)["verdict"] == "notice_heading"
    assert not analyze("target", "different", notice=None)["accepted"]
    assert not analyze("target", None, notice=None)["accepted"]
    assert not analyze(notice=None)["accepted"]
    for args in [{"other": True}, {"date": "20141031"}, {"issuer": dict(ISSUER, status="cancelled")}]:
        with pytest.raises(DataQualityError):
            analyze("target", **args)


def test_change_precedes_subject_and_must_connect_old_issuer_before_change():
    assert analyze()["verdict"] == analyze("old")["verdict"] == "registered_change"
    assert not analyze("foreign")["accepted"]
    assert not analyze("old", date="20141013")["accepted"]
    assert not analyze("old", date="20141015")["accepted"]
    assert not analyze("old", notice=dict(NOTICE, licence=False))["accepted"]
    assert not analyze("old", notice=dict(NOTICE, registration=False))["accepted"]
    different = dict(NOTICE, declared="other")
    assert analyze("target", notice=different)["blocked"]
    assert analyze("target", date="20141016", notice=different)["accepted"]
    with pytest.raises(DataQualityError):
        analyze(notice=dict(NOTICE, agreed={"dates": ["20141101"]}))


def test_corrected_statement_needs_explicit_old_and_new_dates_and_exact_heading():
    item = dict(NOTICE, agreed={"before": ["20141027"]})
    replacement = dict(printed=True, name="target", agreed={"before": ["20141022", "20141027"],
                                                           "after": ["20141022"]})
    assert effective("1200317814.PDF", item, {"1200319162.PDF": replacement}) == "20141022"
    for records in ({}, {"1200319162.PDF": dict(replacement, name="different")}):
        with pytest.raises(DataQualityError):
            effective("1200317814.PDF", item, records)


def test_same_ticker_cannot_take_another_interval_or_organization():
    assert known(dict(ISSUER, day="20141030"), ISSUER, SPANS)
    assert not known(dict(ISSUER, day="20140930"), ISSUER, SPANS)
    assert not known(dict(ISSUER, day="20141001", organization="new"), ISSUER, SPANS)
    assert not known(ISSUER, ISSUER, SPANS)
