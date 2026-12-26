"""Direct wording is distinct from a complete event or its cause."""
from scripts import report_sec_role_links as links


def test_leading_marker_named_officer_and_another_role():
    result = links.links(" (b) Jane Q. Example, the Company's CFO, resigned effective immediately.\n"
                         "(c) The Board appointed our new CEO.")
    assert result["leading_b"] == result["named_in_b"] == result["explicit_in_b"] == result["appointment"] == 1
    assert result["named_officer"] and result["cfo"] and not result["ceo"]
    assert not result["inline_b"]


def test_different_people_and_same_section_are_not_linkage():
    result = links.links("The CEO was appointed to the committee. A director resigned.\n"
                         "The company stated there was no disagreement.")
    assert result["appointment_without_role_link"] and result["director_only"]
    assert not result["named_officer"] and not result["explicit_officer"]


def test_leading_is_separate_from_inline_and_later_paragraphs():
    result = links.links("(b) The board received a letter.\n(c) Alex Morgan stepped down as Chief Executive Officer.")
    assert result["leading_b"] and not result["explicit_in_b"]
    assert result["ceo"] and result["named_officer"]
    result = links.links("See Item 5.02(b) for details.\n(e) Terms of severance.")
    assert result["inline_b"] and result["other_letters"] and not result["leading_b"]
    assert not result["named_officer"]


def test_no_marker_no_transaction_and_header_only():
    item = "Departure of Directors or Certain Officers. The CFO may receive benefits if employment is terminated."
    flags = links.links(item)
    assert flags["no_letter"] and not flags["explicit_officer"]
    assert not flags["director_only"] and not flags["named_officer"]


def test_officer_title_is_not_a_name_and_conditional_language_is_retained():
    item = "If the Chief Financial Officer is terminated for cause, any unvested shares revert."
    flags = links.links(item)
    assert flags["explicit_officer"] and not flags["named_officer"]
    old, _ = links.context(item)
    assert set(links.groups(old)) == {"all", "termination", "conditional_all"}


def test_appointment_proximity_does_not_span_full_stops_or_normalized_lines():
    for sep in (". ", "; ", "\n"):
        result = links.links("The Committee appointed" + sep + "A CFO received an offer.")
        assert not result["appointment"]
    assert not links.links("appointed " + "a" * 50 + " CEO")["appointment"]
