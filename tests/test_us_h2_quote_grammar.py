"""Preserve exact direct phrases and separate clipped names from the quote."""
from scripts.us_h2_quote_grammar import compare, links


def check(t, begin, exhibit):
    return compare(links(t), links(t[begin:]), links(exhibit), begin, len(t), "cfo")


def test_same_normalized_name_needs_an_explicit_office_in_both_sources():
    a = "Taylor Reed, our Chief Financial Officer, has resigned."
    b = "Taylor Reed has resigned as Chief Financial Officer."
    r = check(a, 0, b)
    assert r["named"] and r["stable"] and r["unique_both"]
    other = check(a, 0, b.replace("Financial", "Executive"))
    assert not other["exhibit"] and not other["repeated"]


def test_names_outside_the_citation_cannot_support_the_officer():
    text = "Morgan Miles resigned as chief financial officer."
    clipped = check(text, text.index("resigned"), text)
    assert clipped["literal"] and clipped["outside"] and not clipped["named"]
    assert not clipped["repeated"]


def test_two_named_officers_in_one_exhibit_are_not_a_unique_pair():
    t = "Morgan Miles resigned as chief financial officer."
    r = check(t, 0, t + " Jordan Rose resigned as chief financial officer.")
    assert r["repeated"] and not r["unique_both"]
