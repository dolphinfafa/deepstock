"""Synthetic SEC forms for HTML, comparison boundaries and population accounting."""
from copy import deepcopy

import pytest

from scripts import report_sec_periodic_sections as ss


ROW = dict(form="10-Q", period="2024-03-30", cik=1122)
FACTS = [["form", "10-Q"], ["cik", "0000001122"], ["period", "March 30, 2024"]]
MD = "Item 2. Management's Discussion and Analysis of Financial Condition and Results of Operations"
BODY = "change " * 220 + "\n"
NEXT = "Item 3. Quantitative and qualitative disclosures about market risk"
RISK = "Item 1A. Risk Factors"
AFTER = "Item 2. Unregistered sales of equity securities and use of proceeds"


def measure(text, kind="risk", form="10-Q"):
    return ss.extract(text, ss.headings(text), form, kind)


def test_issuer_period_and_form_must_all_match():
    assert ss.check_facts(FACTS, ROW) == "single"
    assert ss.check_facts(FACTS + [["cik", "12"]], ROW) == "multiple_registrants"
    for k, v in (("period", "2024-03-31"), ("form", "10-Q/A"), ("cik", 111)):
        assert ss.check_facts(FACTS, {**ROW, k: v}) == ("issuer_mismatch" if k == "cik" else k + "_mismatch")
    assert ss.check_facts(FACTS + [["period", "2023-03-31"]], ROW) == "period_mismatch"
    assert ss.check_facts(FACTS + [["period", "unknown"]], ROW) == "unreadable_period"
    for s in ("03/30/2024", "2024-03-30", "Mar. 30 2024"):
        assert ss.parse_period(s) == "2024-03-30"


def test_inline_markup_and_hidden_facts():
    pytest.importorskip("lxml.etree")
    html = """<html><head><style>Item 1A</style></head><body><ix:header>
      <ix:hidden><ix:nonNumeric name="dei:EntityCentralIndexKey">0000001122</ix:nonNumeric></ix:hidden>
      </ix:header><script>secret()</script><div style="display: none;">Wrong</div>
      <p>Item 1A. Risk <span>Fac</span>tors</p>
      <div><ix:nonNumeric name="dei:DocumentType">10-Q</ix:nonNumeric></div>
      <p><ix:nonNumeric name="dei:DocumentPeriodEndDate">March 30, 2024</ix:nonNumeric></p></body></html>"""
    data = ss.structural(html)
    assert data["facts"] == sorted(FACTS)
    assert data["text"] == "Item 1A. Risk Factors\n10-Q\nMarch 30, 2024"


def test_pointers_and_duplicates_are_not_annual_bodies():
    contents = "Table of contents\nItem 1A. Risk Factors\n14\nItem 1B. Unresolved Staff Comments\n22\n"
    k = "\nPart I Item 1A. Risk Factors\n" + BODY + "Item 1B. Unresolved Staff Comments\n"
    result = measure(contents + k, form="10-K")
    assert result["status"] == "long" and result["words"] == 220 and result["contents"] == 1
    assert measure((k + "\n" + BODY) * 2, form="10-K")["status"] == "ambiguous"
    assert measure(RISK + "\n" + BODY, form="10-K")["status"] == "unbounded"
    interrupted = BODY + RISK + "\n" + BODY + RISK + "\n" + BODY + AFTER
    assert measure(interrupted)["status"] == "repeated_or_unbounded"
    assert measure("See Item 1A. Risk Factors\n" + BODY)["status"] == "no_heading"


def test_recognize_quarterly_parts_and_qualification():
    first = "Part I, " + MD + "\n" + BODY + NEXT
    second = "\nPart II Item 1A.\nRisk Factors\nThere have been no material changes except as set forth below.\n"
    text = first + second + BODY + AFTER + "\nother"
    risk = measure(text)
    assert risk["status"] == "unchanged_wording" and risk["qualified"]
    assert text[risk["stop"]:].startswith(AFTER)
    assert measure(text, "mdna")["words"] == 220
    assert measure("Part II " + MD + "\n" + BODY + NEXT, "mdna")["status"] == "no_heading"
    assert measure(MD + "\n" + BODY + "Item 3. Defaults Upon Senior Securities", "mdna")["status"] == "unbounded"
    assert measure(RISK + "\nSee our annual report for the disclosures required here.\n" + AFTER)["status"] == "short_reference"


def test_length_independent_of_annual_versus_quarterly_constraints():
    text = "Part II Item 7.\nManagement\u2019s Discussion and Analysis\n" + BODY + "Item 7A. Quantitative Disclosures"
    assert measure(text, "mdna", "10-K")["status"] == "long"
    assert measure(text, "mdna", "10-Q")["status"] == "no_heading"
    assert ss.classify("word " * 199, "risk")["status"] == "short"
    assert ss.classify("word " * 200, "risk")["status"] == "long"


def test_short_long_and_multi_registrant_cannot_be_pooled():
    row = dict(identity="single", risk=ss.classify(BODY, "risk"), mdna=ss.classify(BODY, "mdna"))
    prior = deepcopy(row)
    assert ss.pair_flags(row, prior)["both_long_sole"] == 1
    prior["identity"] = "multiple_registrants"
    flags = ss.pair_flags(row, prior)
    assert flags["both_long"] and not flags["both_long_sole"]
    prior["risk"] = ss.classify("No material changes.", "risk")
    assert not ss.pair_flags(row, prior)["both_long"]
    prior["identity"] = "period_mismatch"
    assert not ss.pair_flags(row, prior)["mdna_long"]
