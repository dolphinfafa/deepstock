"""Disagreements are evidence about document structure only."""
import pytest

from scripts import report_sec_disputed_sections as review

pytest.importorskip("lxml")
INTRO = "Management's Discussion and Analysis"
HEADING = "Item 2. " + INTRO + " of Financial Condition and Results of Operations"
NEXT = "Item 3. Quantitative and Qualitative Disclosures About Market Risk"
LAST = "Item 4. Controls and Procedures"


def test_native_headers_and_repeated_caption():
    raw = (f"<div>{INTRO}</div><p>Table of Contents</p><div hidden>Other</div><p>{HEADING}</p>"
           "<div>business discussion</div>")
    stream = review.navigation(raw)[0]
    edges = review.blocks(raw, stream)
    n = stream.index("business")
    a = review.check_start(stream, edges, "10-Q", "mdna", n, 0)
    assert a["finding"] == "repeated_caption_before_numbered_heading"
    assert a["captions"] == 2 and a["numbered"] == 1 and not a["confirmed_link"]
    assert review.check_start(stream, edges, "10-Q", "mdna", n - 2, 0)["finding"] == "unresolved_start"


def example(link, text):
    raw = f'<div>{link}</div><p>section</p>{text}<p>details</p><p>{LAST}</p>'
    stream, ptr, links = review.navigation(raw)
    info = dict(targets=[stream.rindex("section")], end_target=stream.rindex("Item4."), end_item="4")
    return review.check_end(stream, review.blocks(raw, stream), ptr, links, "10-Q", "mdna",
                            stream.rindex("Item3."), info)


def test_displaced_or_missing_link_does_not_invalidate_a_standalone_block():
    link = f'<a href="#item">{NEXT}</a>'
    content = f'<p id="item">Table of Contents</p><p>{NEXT}</p>'
    earlier = example(link, content)
    assert earlier["finding"] == "contents_marker" and earlier["offset"] == -15
    assert earlier["earlier_isolated"] and not earlier["confirmed_link"]
    assert example(link, f'<p id="item">{NEXT}</p>')["finding"] == "exact_caption"
    split = NEXT[:18] + '<span id="item">' + NEXT[18:] + '</span>'
    assert example(link, f"<p>{split}</p>")["finding"] == "within_printed_heading"
    assert example("", content)["finding"] == "printed_without_matching_link"
    assert example('<a href="#item">Item 3</a>', content)["finding"] == "item_number_only"
    assert example(link, f'<p>See {NEXT}</p>')["finding"] == "no_isolated_title"


def test_an_inline_cross_reference_or_the_wrong_part_is_inadequate():
    link = f'<a href="#item">{NEXT}</a>'
    for text in (f"{NEXT} of that filing", f"Part II. {NEXT}", "Item 3. Defaults Upon Senior Securities"):
        assert example(link, f'<p id="item">{text}</p>')["finding"] == "no_isolated_title"
    both = example(link + '<a href="#other">Item 3</a>',
                   f'<p id="other">Table of Contents</p><p id="item">{NEXT}</p>')
    assert both["finding"] == "competing_targets"
