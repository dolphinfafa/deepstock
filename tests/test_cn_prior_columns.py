"""Cited page diagnostics never replace dated evidence or round a candidate."""
from decimal import Decimal

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_prior_columns as columns
from scripts import report_cn_prior_pages as pages
from scripts.report_cn_correction_evidence import amount


def test_cited_amounts_retain_finer_and_coarser_precision():
    sheet = pages.sheet()
    assert len(sheet) == 49 and sum(r["unit"] == "milliyuan" for r in sheet) == 1
    assert {r["code"] for r in sheet if r["unit"] == "yuan"} == {"600597"}
    assert len(pages.occurrences("1,001.20 1,001.200 1,001.20", "1001.20")) == 2
    assert pages.occurrences("-1,001.20", "-1001.20") == [0]
    for invalid in ("-1,001.20", "- 1,001.20", "1,001.209", "11,001.20", "(1,001.20)", "1,001.20%"):
        assert not pages.occurrences(invalid, "1001.20")


def test_three_digit_statement_and_two_digit_summary_match_only_as_printed():
    terms = [dict(update_flag="0", n_income_attr_p=Decimal("125.138")),
             dict(update_flag="1", n_income_attr_p=Decimal("125.14"))]
    evidence = [dict(role="statement", stage="comparison", value="125.138", readings=2),
                dict(role="after", stage="comparison", value="125.14", readings=1),
                dict(role="revised", stage="later_comparison", value="125.14", readings=2)]
    result = columns.printed(terms, evidence)
    assert result["0"] == {"comparison": [["statement", 2]]}
    assert result["1"] == {"comparison": [["after", 1]], "later_comparison": [["revised", 2]]}
    assert columns.printed(terms[::-1], evidence) == result
    with pytest.raises(DataQualityError):
        columns.printed([terms[0]] * 2, evidence)


def test_later_revision_keeps_its_own_date_when_both_candidates_exist():
    item = ["000001.SZ", "20180930", "20181023", amount(1500), "20191024", "?", "20191129",
            "interim", "20190930", "20191024", "original"]
    source = dict(item=item, current=[["20191024", [["1", amount(2300)]]]])
    terms = [dict(update_flag="0", n_income_attr_p=15), dict(update_flag="1", n_income_attr_p=9)]
    versions = {"prior": dict(own=["a"], revisions=[]),
                "comparison": dict(own=["b"], revisions=["c"]), "current": dict(own=["b"], revisions=["c"])}
    linked = dict(item=item, version=versions, own="identity", names="same")
    original = dict(period="20180930", day="20181023", code="000001", title="unmarked")
    current = dict(original, period="20190930", day="20191024")
    identity = {"a": original, "b": current, "c": dict(current, day="20191025", title="revised")}
    observed = [
        dict(path=key, code="000001", period="20180930", value=value, unit="fen", readings=2, stage=role, role=role)
        for key, role, value in (("a", "prior", "15.00"), ("b", "current", "23.00"),
                                 ("b", "comparison", "15.00"), ("c", "later_comparison", "9.00"))]
    def read():
        return columns.describe(source, linked, observed, terms, identity)
    assert read()["on_date"] == ["0"] and read()["revision"] == ["1"]
    assert columns.summary([read()])["pairs"]["either"] == 2
    for bad in ("20191024", "20191129", "20191201"):
        identity["c"]["day"] = bad
        with pytest.raises(DataQualityError):
            read()
