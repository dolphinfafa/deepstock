"""Keep the strict veto, even if a second, limited structural test succeeds."""
from datetime import date

import pytest

from deepstock.data.store import DataQualityError
from scripts import sec_additional_tables as second
from scripts.report_sec_attachment_losses import position_failure
from scripts.report_sec_attachment_spacing import read
from scripts.report_sec_exhibit_only import horizon
from scripts.report_sec_rejected_markup import term


FILE = "a" * 64
WIDTH = '<tr style="visibility:collapse;"><td style="width:40%"></td><td style="width:60%"></td></tr>'


def table(head=WIDTH, amount="0.93", other=""):
    return ("<table>" + head + "<tr><td></td><td colspan='2'>Three Months Ended March 31, 2024</td>"
            "<td colspan='2'>Three Months Ended March 31, 2023</td></tr>"
            "<tr><td>Net earnings per share</td></tr>"
            "<tr><td>Basic</td><td>$</td><td>1.61</td><td>$</td><td>0.99</td></tr>"
            "<tr><td>Diluted</td><td>$</td><td>1.52</td><td>$</td><td>(" + amount + ")</td></tr>"
            + other + "</table>")


def check(raw):
    before, after, _, _ = read(raw, FILE)
    corpus = {FILE: raw}
    initial, physical = [horizon(g, corpus, "10-Q", date(2024, 4, 26)) for g in (before, after)]
    assert initial["current_check"] == ["markup", "markup"] and not initial["paired"]
    return term(initial, position_failure(before, initial, corpus), physical, before, after, corpus)


def test_width_row_preserves_currency_sign_date_and_layout():
    raw = table()
    inspected = second.inspect(raw, 0)
    assert inspected[1][0] == [] and len(inspected[0][0]) == 2
    assert inspected[-1]["controls"] == [[0, 0, 0, 1], [0, 1, 1, 2]]
    result = check(raw)
    assert result["paired"] and not result["strict"] and result["positions_unchanged"]
    assert result["evidence"]["layout"] == "width_row" and result["result"] == "confirmed"
    assert all(r["column"] == [4, 5] and r["end"] == "2023-03-31" and "signed" not in r for r in result["prior"])
    assert check(table(amount="0.92"))["prior"] != result["prior"]


@pytest.mark.parametrize("bad", [
    WIDTH.replace("></td>", ">0</td>"),
    WIDTH.replace("></td>", ">&minus;</td>"),
    WIDTH.replace("></td>", "><font></font></td>"),
    WIDTH.replace("40%", "40%;opacity:0"),
    WIDTH.replace("40%", "1000pt"),
    WIDTH.replace("40%", "40%;color:white"),
    WIDTH.replace("<td ", "<td title='name' "),
    WIDTH.replace("<td ", "<td hidden "),
    WIDTH.replace("<td ", "<td colspan='2' "),
    WIDTH.replace("collapse", "hidden"),
    WIDTH + WIDTH, "", "<tr></tr>" + WIDTH,
])
def test_reject_alternatives_to_an_empty_first_row(bad):
    with pytest.raises(DataQualityError):
        second.inspect(table(bad), 0)


@pytest.mark.parametrize("extra", [
    "<tr><td style='display:none'></td></tr>", "<tr><td style='font-size:0'>1</td></tr>",
    "<tr><td style='visibility:collapse'>1</td></tr>", "<tr><td><img></td></tr>",
    "<tr><td aria-label='1'></td></tr>", "<tr><td style='text-indent:-700pt'>1</td></tr>",
    "<tr><td colspan='1' colspan='2'>1</td></tr>", "<tr><td rowspan='2'></td></tr>",
    "<tr><td><div style='position:absolute'>x</div></td></tr>",
])
def test_controls_elsewhere_or_alternative_text_still_block(extra):
    with pytest.raises(DataQualityError):
        second.inspect(table(other=extra), 0)


def span_table():
    span = "<td colspan='3' rowspan='2'>Percentage Change</td>"
    return ("<table><tr><td>Quarter</td>" + span + "<td>Annual</td>" + span + "</tr>"
            "<tr><td>2024</td><td>2023</td></tr>"
            "<tr><td style='display:none'></td><td>$</td></tr></table>")


def test_two_spanning_headers_reserve_their_own_columns_in_both_views():
    rows, shown, addresses, info = second.inspect(span_table(), 0)
    assert info["spans"] == [[0, 1, 2], [0, 3, 2]] and info["controls"] == [[2, 0, 0, 1]]
    assert rows[1] == shown[1] == [(0, 1, "2024"), (4, 5, "2023")]
    assert rows[2][1] == (1, 2, "$") and shown[2][0] == (0, 1, "$") and (2, 0) not in addresses


@pytest.mark.parametrize("initial, replacement", [
    ("Percentage Change", "Diluted EPS"), ("rowspan='2'", "rowspan='3'"),
    ("colspan='3'", "colspan='2'"), (">2024<", ">2024</td><td colspan='9'><"),
    ("display:none", "display:none;background:url(x)"), ("none'></td>", "none'>0</td>"),
    ("<td>2024", "<td colspan='2'>2024"),
])
def test_unsupported_span_overlap_or_hidden_content(initial, replacement):
    with pytest.raises(DataQualityError):
        second.inspect(span_table().replace(initial, replacement), 0)


def test_second_reader_checks_the_entire_column_membership_and_signed_value():
    raw = table()
    full = second.inspect(raw, 0)
    terms, _, _, _ = read(raw, FILE)
    pair = [r for r in terms if r["end"] == "2024-03-31"]
    assert second.read(full, pair) == "verified"
    assert second.read(full, [dict(pair[0], signed="-1.61"), pair[1]]) == "amount"
    assert second.read(full, [dict(pair[0], end="2024-03-30"), pair[1]]) == "timing_column"
    full[2][1, 1] = (1, [0, 3])
    assert second.read(full, pair) == "header_displaced"
