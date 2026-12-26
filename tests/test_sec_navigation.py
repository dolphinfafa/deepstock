"""Validate section navigation using synthetic EDGAR-like HTML only."""
from hashlib import sha256

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_navigation as nav
from scripts.report_sec_periodic_sections import structural

pytest.importorskip("lxml")


def sample():
    return """<html><body>
    <a href="#body">Item 1A. Risk Factors</a>
    <a href="#next">Item 1B. Unresolved Staff Comments</a>
    <p id="body">Item 1A. Risk Factors</p>
    <p>Changing the rules affects exposure to uncertainty.</p>
    <p id="next">Item 1B. Unresolved Staff Comments</p>
    <p>None.</p></body></html>"""


def observations(body, *, truncate=0):
    text = structural(body)["text"]
    start = text.index("Item 1A. Risk Factors\nChanging") + len("Item 1A. Risk Factors")
    stop = text.index("Item 1B. Unresolved Staff Comments\nNone") - truncate
    saved = dict(form="10-K", normalized_sha256=sha256(text.encode()).hexdigest(),
                 risk=dict(start=start, stop=stop, words=7, digest=sha256(text[start:stop].encode()).hexdigest()),
                 mdna=dict(words=None))
    return text, saved


def status(body, **kwargs):
    text, saved = observations(body, **kwargs)
    return nav.assess(body, text, saved)["risk"]["status"]


def test_fragment_must_land_on_each_recorded_heading():
    assert status(sample()) == "both"
    assert status(sample(), truncate=15) == "end_disagreement"
    text, saved = observations(sample())
    saved["risk"]["status"] = "long"
    result = {"mdna": {"status": "no_caption"},
              "risk": {"status": "end_disagreement", "end_item": "1c"}}
    assert nav.discrepancies(text, saved, result) == [("10-K_risk", "end_1b_to_1c", True)]
    assert status(sample().replace('id="body"', 'id="other"')) == "unresolved_link"
    assert status(sample().replace('id="next"', 'id="none"')) == "start_only"
    assert status(sample().replace('<p id="body">', '<a name="body"></a><p>')) == "both"


def test_hidden_ids_external_pages_and_duplicate_targets():
    hidden = '<div style="display:none"><p id="body">Item 1A. Risk Factors</p></div>'
    assert status(sample().replace("<body>", "<body>" + hidden)) == "both"
    assert status(sample().replace("<body>", '<body><a name="body">Duplicate</a>')) == "unresolved_link"
    assert status(sample().replace('href="#body"', 'href="https://example.org/#body"')) == "no_caption"
    assert status(sample().replace("Item 1A. Risk Factors</a>", "7</a>")) == "no_caption"


def test_same_caption_can_have_two_forward_destinations():
    body = sample().replace("<body>", '<body><a href="#other">Risk Factors</a><p id="other">Risk Factors</p>')
    assert status(body) == "ambiguous_start"
    moved = sample().replace('<p id="body">', '<div id="body">Cover page text.</div><p>')
    assert status(moved) == "imprecise_target"


def test_wrong_part_or_table_reference_is_insufficient():
    assert nav.qualify("Part I Item 2. Management's Discussion & Analysis", "i", "2", nav.PHRASE["mdna"])
    assert not nav.qualify("Part II Item 2. Management's Discussion & Analysis", "i", "2", nav.PHRASE["mdna"])
    assert not nav.qualify("See Item 1A. Risk Factors", "i", "1a", nav.PHRASE["risk"])
    assert not nav.qualify("Item 3. Defaults Upon Senior Securities", "i", "3", "quantitative")
    assert not nav.qualify("Item 1A", "i", "1a", nav.PHRASE["risk"])
    assert not nav.heading_start("PARTIIITEM2ManagementsDiscussionandAnalysis", 0, "i", "2", nav.PHRASE["mdna"])


def test_offsets_and_hashes_stay_pinned():
    text, saved = observations(sample())
    with pytest.raises(DataQualityError):
        nav.assess(sample(), text + " ", saved)
    saved["risk"]["start"] += 1
    with pytest.raises(DataQualityError):
        nav.assess(sample(), text, saved)
    assert nav.position_map(" a b   c", [0, 2, 8]) == {0: 0, 2: 1, 8: 3}
    with pytest.raises(DataQualityError):
        nav.position_map("abc", [4])
