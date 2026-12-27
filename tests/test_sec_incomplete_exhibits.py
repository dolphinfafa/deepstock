"""Verify printed EPS, attachment integrity, incomplete cells, and the original versus supplemental distinction."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import sec_eps_caption as c
from scripts.report_sec_exhibit_only import pin, redacted
from scripts.report_sec_incomplete_alignment import compare
from scripts.report_sec_incomplete_earlier import proposed
from scripts.report_sec_incomplete_publication import DOCS, FILE, PUBLIC, verified


def line(*text):
    return "<tr>" + "".join("<td>" + v + "</td>" for v in text) + "</tr>"


def money(label, a, b):
    return line(label, "$", a, "$", b)


HEAD = line("", "", "Three Months Ended March 31, 2024", "", "Three Months Ended March 31, 2023")
HIDDEN = '<tr><td style="display:none"></td></tr>'


def table(mode):
    if mode == "conversions":
        content = (money("Basic " + c.CREDIT, "1.48", "(1.18)") + line("") + line(c.SHARES, "100", "110")
                   + line("") + money("Diluted " + c.CREDIT + c.CONVERSIONS, "1.47", "(1.17)"))
    elif mode == "spacing":
        content = (line(c.CONTEXT) + money("- Basic", "1.48", "(1.18)") + HIDDEN * 3
                   + money("- Diluted", "1.47", "(1.17)") + line("Average number of shares outstanding:")
                   + line("- Basic", "90") + line("- Diluted", "100"))
    else:
        content = money(c.COMMON, "1.48", "(1.18)") + money(c.ASSUMING, "1.47", "(1.17)")
    return "<html><body><table>" + HEAD + content + "</table></body></html>"


def restore(raw):
    locations = [dict(row, version="x") for row in c.first.scan(raw)["cells"]]
    assert [v["kind"] for v in locations] == ["basic", "basic"]
    old = deepcopy(locations)
    check = c.attempt(raw, locations[0], locations)
    assert old == locations
    return check, locations


@pytest.mark.parametrize("mode", ("assuming", "conversions", "spacing"))
def test_distinct_original_signed_rows(mode):
    x, locations = restore(table(mode))
    assert x["rule"] == mode and x["paired"] and x["eligible"] == "located"
    assert x["main"][0] == redacted(locations)[0] and x["prior"][0] == redacted(locations)[1]
    assert x["main"][1]["amount"] == pin("1.47") and x["prior"][1]["amount"] == pin("-1.17")
    assert x["prior"][1]["column"] != x["main"][1]["column"]
    assert x["prior"][1]["label_sha"] == x["main"][1]["label_sha"]
    assert x["main"][1]["row"] != x["main"][0]["row"]
    assert len(x["controls"]) == (3 if mode == "spacing" else 0)


@pytest.mark.parametrize("replacement", [
    "Average number of shares outstanding - assuming dilution", c.ASSUMING + " class A",
    "Basic and diluted EPS", "EPS from continuing operations - assuming dilution", "Assuming dilution",
])
def test_exact_alternative_caption_only(replacement):
    raw = table("assuming").replace(c.ASSUMING, replacement)
    assert c.signature(c.first.grid(c.tables(raw)[1][0]), 1) is None


def test_duplicate_qualified_and_detached_signs_remain_incomplete():
    raw = table("assuming")
    original = restore(raw)[1]
    for changed in (raw.replace("1.47", "-</td><td>1.47"), raw.replace("1.47", ""),
                    raw.replace("1.47", "1.47%"), raw.replace("1.47", "1.47</td><td>)"),
                    raw.replace("</table>", money(c.ASSUMING, "1.47", "(1.17)") + "</table>"),
                    raw.replace("</table>", line("Adjusted net income") + "</table>"),
                    raw.replace("March 31, 2024", "March 31, 2025")):
        assert not c.attempt(changed, original[0], original)["paired"]


def test_only_empty_spacers_and_matching_attribution():
    raw = table("spacing")
    original = restore(raw)[1]
    for changed in (raw.replace(HIDDEN, line("")), raw.replace(HIDDEN, HIDDEN.replace("></td>", ">1.00</td>"), 1),
                    raw.replace(HIDDEN, "", 1), raw.replace(c.CONTEXT, "Average shares outstanding:")):
        assert not c.attempt(changed, original[0], original)["paired"]
    raw = table("conversions")
    original = restore(raw)[1]
    for changed in (raw.replace("including", "excluding"), raw.replace("Basic " + c.CREDIT, "Other"),
                    raw.replace(c.SHARES, "Preferred stock"), raw.replace("Steel Dynamics", "Other issuer")):
        assert not c.attempt(changed, original[0], original)["paired"]


def test_different_attachments_and_count_labels_remain_separate():
    anchor = restore(table("assuming"))[1][0]
    raw = "<table>" + line("Average diluted shares outstanding") + "</table>"
    seen = c.mentions({"x": raw, "y": table("conversions"), "z": "<p>no mention</p>"}, anchor)
    assert seen["z"]["literal"] == 0 and seen["x"]["locations"][0]["reason"] == "shares"
    assert {m["where"] for m in seen["y"]["locations"]} == {"other_document"}


def test_earlier_link_and_same_file_cannot_turn_into_original_eligibility():
    read, cells = restore(table("assuming"))
    original = dict(current="incomplete", paired=False, main=[], end="2024-03-31")
    view = dict(read, original=pin(original), end=original["end"], retained="basic", earlier_cells=redacted(cells),
                strict=False, basis="assuming", version="x", table=0, lag_days=11)
    base = {"checks": {"10-Q": original}}
    root = dict(links={"x": dict(direct=True, visible=True)}, item=[True, True])
    term = proposed(view, "10-Q", base, root)
    assert term["visible"] and not term["strict"] and term["end"] == "2023-03-31"
    issued = dict(source={"version": "x"}, cells=[{k: v for k, v in t.items() if k != "version"} for t in cells])
    missing = dict(current=None, candidates=[])
    out = compare("10-Q", view, issued, missing, {})
    assert not out["links"] and out["supplement"] and out["status"] == "no_report"
    with pytest.raises(DataQualityError):
        proposed(dict(view, earlier_cells=[]), "10-Q", base, root)
    with pytest.raises(DataQualityError):
        compare("10-Q", view, dict(issued, cells=[]), missing, {})
    with pytest.raises(DataQualityError):
        compare("10-Q", dict(view, strict=True), issued, missing, {})


def test_registered_pages_have_their_own_times():
    items = verified(DOCS / FILE, PUBLIC)
    assert [v["index"] for v in items] == ["69", "149", "193"]
    assert all(v["source"] == v["clock_source"] for v in items)
