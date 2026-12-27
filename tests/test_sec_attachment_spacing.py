"""Keep spacing diagnostics independent of reported values, dates and later comparisons."""
from datetime import date

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_attachment_losses as loss
from scripts import report_sec_attachment_spacing as space
from scripts.report_sec_exhibit_only import horizon, redacted
from scripts.report_sec_spacing_earlier import added

CONTROL = "<td style='display:none'></td>"
VERSION = "a" * 64


def table(empty=CONTROL, nonstandard="", amount="2.20", heading=None):
    spacer = empty if heading is None else heading
    return ("<html><body><table><tr><th></th>" + spacer +
            "<th colspan='2'>3 Months Ended March 31, 2024</th>"
            "<th colspan='2'>3 Months Ended March 31, 2023</th></tr>"
            "<tr><th>Net income per share</th></tr>"
            "<tr><td>Basic</td>" + empty + "<td>$</td><td>2.23</td><td>$</td><td>0.98</td></tr>"
            "<tr><td>Diluted</td>" + empty + "<td>$</td><td>" + amount + "</td><td>$</td><td>(0.94)</td></tr>"
            + nonstandard + "</table></body></html>")


def assess(raw, terms):
    return horizon(terms, {VERSION: raw}, "10-Q", date(2024, 4, 2))


def test_only_the_attribution_changes_and_the_second_reader_keeps_both_positions():
    source = table()
    old, revised, stops, notes = space.read(source, VERSION)
    assert loss.inspect(source) == ([], {"no_amount": 1}) and stops == {"no_amount": 1}
    assert old == [] and notes[0]["controls"] == [[n, 1, 1, 2] for n in (0, 2, 3)]
    assert notes[0]["rows"] == [2, 3] and notes[0]["amounts"] == notes[0]["added"] == 4
    assert all(r["column"] in ([3, 4], [5, 6]) and r["row"] in (2, 3) for r in revised)
    assert revised[-1]["signed"].startswith("-")
    check = assess(source, revised)
    assert check["paired"] and not check["strict"]
    first = {"checks": {"10-Q": assess(source, old)}}
    second = dict(checks={"10-Q": check}, prior="no_cells", changes={"10-Q": "gained"},
                  documents={VERSION: dict(cells=redacted(revised), tables=notes)})
    detail = added(first, second, "10-Q")
    assert detail["end"] == "2023-03-31" and detail["latest"] == "2024-03-31"
    second["documents"][VERSION]["cells"][0]["column"] = [7, 8]
    with pytest.raises(DataQualityError):
        added(first, second, "10-Q")


@pytest.mark.parametrize("extra", [
    "<tr><td style='display:none'>0</td></tr>",
    "<tr><td style='display:none'>-</td></tr>",
    "<tr><td style='display:none'><script></script></td></tr>",
    "<tr><td style='display:none'><input></td></tr>",
    "<tr><td style='display:none'><img></td></tr>",
    "<tr><td style='display:none'><span title='1.15'></span></td></tr>",
    "<tr><td rowspan='2'></td></tr><tr></tr>",
    "<tr><td hidden></td></tr>",
    "<tr><td style='visibility:hidden'></td></tr>",
    "<tr><td style='display:none;background:url(x)'></td></tr>",
])
def test_any_ambiguous_location_in_any_row_blocks_the_entire_table(extra):
    prior, after, _, notes = space.read(table(nonstandard=extra), VERSION)
    assert not after and not prior and notes[0]["status"] in {"content", "structure"}


def test_repeated_tables_strict_signs_and_projected_headings_cannot_be_dropped():
    body = table(heading="<td></td>")
    _, items, _, _ = space.read(body, VERSION)
    assert items and not assess(body, items)["paired"]
    signed = table().replace("<td>$</td><td>2.20", "<td>-</td><td>2.20")
    _, signed_cells, _, _ = space.read(signed, VERSION)
    assert not assess(signed, signed_cells)["paired"]
    both = table("").replace("</body></html>", "") + table().removeprefix("<html><body>")
    before, all_cells, _, _ = space.read(both, VERSION)
    assert len(before) == 4 and len(all_cells) == 8 and all_cells[:4] == before
    assert assess(both, all_cells)["current"] == "repeated"
    changed = table("").removesuffix("</body></html>") + table(amount="1.75").removeprefix("<html><body>")
    assert assess(changed, space.read(changed, VERSION)[1])["current"] == "conflict"


def test_disallow_lost_or_shifted_verified_pair():
    comparable = dict(paired=True, strict=True, main=["x"], prior=["y"], end="2024-03-31")
    original = dict(checks={"10-Q": comparable})
    for state, changed in (("lost", comparable), ("kept", dict(comparable, prior=["z"]))):
        with pytest.raises(DataQualityError):
            added(original, dict(changes={"10-Q": state}, checks={"10-Q": changed}), "10-Q")


def test_stage_and_baseline_include_nonqualifying_tables():
    rows, outcomes = loss.inspect("<table><tr><td>other</td></tr></table>" + table(""))
    assert outcomes == {"no_concept": 1, "dated": 1} and len(rows) == 4
    assert not space.read(table("").replace("Basic", "Adjusted basic"), VERSION)[1]
