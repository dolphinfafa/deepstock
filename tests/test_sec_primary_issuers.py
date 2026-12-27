from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_primary_windows as clocks
from scripts import sec_primary_issuers as primary

EVENT = dict(cik=321, accession="0000000321-24-000011")
FILE = "exhibit99.htm"
DEST = "/Archives/edgar/data/321/000000032124000011/" + FILE
CONTEXT = """<xbrli:context id="one"><xbrli:entity>
<xbrli:identifier scheme="http://www.sec.gov/CIK">0000000321</xbrli:identifier>
</xbrli:entity></xbrli:context>"""
FACT = '<ix:nonNumeric name="dei:EntityCentralIndexKey" contextRef="one">0000000321</ix:nonNumeric>'


def sample(context=CONTEXT, key=FACT, body="", form="8-K", raw=FILE):
    return f"""<html><body><ix:header><ix:resources>{context}</ix:resources>
    <ix:hidden>{key} Item 2.02</ix:hidden></ix:header>
    <ix:nonNumeric contextRef="one" name="dei:DocumentType"><b>{form}</b></ix:nonNumeric>
    <a href="{raw}">exhibit</a>{body}</body></html>"""


def read(**kwargs):
    pytest.importorskip("lxml")
    return primary.check(sample(**kwargs), EVENT, {FILE: "v"})


def test_one_issuer_requires_both_complete_reads_and_hidden_facts_are_not_visible_text():
    result = read()
    assert result["single"] and result["status"] == "single"
    assert result["item"] == [False, False]
    assert result["identity"][0]["hidden"] == {"cik": 1}
    assert read(body="<div>Item <b>2.</b>02</div>")["item"] == [True, True]
    assert read(body="<div style='display:none'>Item 2.02</div>")["item"] == [False, False]
    assert read(body="Item 2.025")["item"] == [False, False]
    assert read(form="8-K/A")["status"] == "form_mismatch"
    assert read(key="")["status"] == "missing_facts"
    assert read(key=FACT.replace("321", "222"))["status"] == "issuer_mismatch"
    assert read(key=FACT.replace("321", "+32"))["status"] == "malformed"
    assert read(key=FACT.replace('contextRef', 'continuedAt="next" contextRef'))["status"] == "malformed"


def test_joint_dei_keys_remain_joint_even_with_one_issuer_across_all_contexts():
    result = read(key=FACT + FACT.replace("321", "654"))
    assert not result["single"] and result["status"] == "multiple_registrants"
    assert result["identity"][1]["scope"] == "same"
    identical = read(key=FACT + FACT)
    assert identical["single"]
    multiple = read(context=CONTEXT + CONTEXT.replace("321", "654").replace("one", "second"))
    assert not multiple["single"] and multiple["status"] == "single"
    assert multiple["identity"][0]["scope"] == "several"


@pytest.mark.parametrize("source", ["", CONTEXT * 2, CONTEXT.replace("321", "789"),
                                    CONTEXT.replace("/CIK", "/ticker"), CONTEXT.replace("one", "other")])
def test_context_references_are_required_and_must_be_unique(source):
    assert read(context=source)["status"] == "unresolved_context"


def test_nonempty_unsupported_or_duplicate_attributes_fail_closed():
    assert read(key=FACT.replace('contextRef="one"', 'contextRef="one" contextRef="two"'))["status"] == "readers_differ"
    stream = primary.Stream()
    stream.feed('<ix:nonNumeric name="dei:DocumentType">8-K')
    assert stream.result() is None


def test_two_copies_must_have_the_same_literal_destination_and_visibility():
    result = read(body=f'<a style="display:none" href="{FILE}">Other</a>')
    assert result["links"]["v"] == dict(direct=True, visible=True, counts=[2, 2])
    assert not read(body='<base href="https://example.test/">')["links"]["v"]["direct"]
    assert not read(raw="../"+FILE)["links"]["v"]["direct"]


@pytest.mark.parametrize("target", [FILE, FILE + "#a", "./" + FILE, DEST, "https://www.sec.gov" + DEST])
def test_only_matching_primary_and_sec_filenames(target):
    assert primary.destination(target, EVENT, FILE)


@pytest.mark.parametrize("target", [
    "../" + FILE, "./%2e./" + FILE, "x/../" + FILE, "%2f" + FILE, FILE + "?url=other.htm",
    "https://example.org" + DEST, "//www.sec.gov" + DEST, "https://www.sec.gov@other.org" + DEST,
    "https://www.sec.gov" + DEST.replace("/321/", "/123/"), DEST.replace("000011", "000012"),
    "javascript:alert(1)#" + FILE, FILE + "\n", "http://www.sec.gov" + DEST, "other/" + FILE, FILE + "?",
])
def test_never_use_basename_alone_for_other_origins_or_directories(target):
    assert not primary.destination(target, EVENT, FILE)


def test_original_and_three_source_bounds_preserve_entire_published_minute():
    assert clocks.intersect([300, 300], [350, 410], None) == ([300, 300], "sec", None)
    assert clocks.intersect([400, 400], [350, 410], [360, 360]) == ([350, 400], "overlap", [350, 360])
    assert clocks.intersect([410, 410], [350, 410], [330, 330]) == ([350, 410], "overlap", [330, 330])
    assert clocks.intersect([411, 411], [350, 410], [330, 330]) == ([350, 410], "publication", [330, 330])
    for arguments in (([0, 0], [350, 410], None), ([200, 201], [350, 410], [20, 20]),
                      ([300, 300], [350, 411], None), ([300, 300], [350, 410], [0, 0])):
        with pytest.raises(DataQualityError):
            clocks.intersect(*arguments)


def test_publisher_needs_same_two_years_signed_concepts_and_duration():
    row = dict(form="10-Q", reading="signed", end="2024-03-31", prior_end="2023-03-31",
               basic="2.23", diluted="2.21", prior_basic="-0.42", prior_diluted="-0.40")
    view = dict(paired=True)
    for key, prefix in (("main", ""), ("prior", "prior_")):
        view[key] = [dict(kind=k, form="10-Q", end=row[prefix + "end"], amount=clocks.token(row[prefix + k]))
                     for k in clocks.KINDS]
    assert clocks.public_fields(row, view)
    for change in (dict(form="10-K"), dict(prior_basic="0.42"), dict(end="2023-12-31"), dict(reading="incomplete")):
        with pytest.raises(DataQualityError):
            clocks.public_fields({**row, **change}, view)
    assert not clocks.public_fields(dict.fromkeys(clocks.VALUES, "") | dict(reading="incomplete"), view)
    duplicated = deepcopy(view)
    duplicated["prior"][1] = duplicated["prior"][0]
    with pytest.raises(DataQualityError):
        clocks.public_fields(row, duplicated)


def test_explicit_child_font_size_does_not_restore_hidden_ancestors():
    pytest.importorskip("lxml")
    suffix = f'<span style="font-size: 10pt">Item 2.02 <a href="{FILE}">exhibit</a></span>'
    for style, expected in (("font-size:0", True), ("font-size:0pt", True), ("visibility:hidden", False),
                            ("display:none", False), ("display:none; font-size:0pt", False)):
        raw = sample(raw="other.htm", body=f'<div style="{style}">{suffix}</div>')
        initial = primary.check(raw, EVENT, {FILE: "v"})
        fresh = primary.check(raw, EVENT, {FILE: "v"}, recover_size=True)
        assert initial["item"] == [False, False] and not initial["links"]["v"]["visible"]
        assert fresh["item"] == [expected, expected] and fresh["links"]["v"]["visible"] == expected
        assert fresh["single"] == initial["single"] and fresh["links"]["v"]["direct"]
    for rule in ("10%", "1em", "inherit", "unset", "0.0pt", "larger", "10px; font-size: 0"):
        node = suffix.replace("10pt", rule)
        raw = sample(raw="other.htm", body=f'<div style="font-size:0">{node}</div>')
        assert not primary.check(raw, EVENT, {FILE: "v"}, recover_size=True)["links"]["v"]["visible"]
