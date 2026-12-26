"""The second report check must stand on its own physical coordinates and period."""
import pytest

from scripts.report_sec_exhibit_eps import scan
from scripts.report_sec_exhibit_pairs import IndependentTable, dated, exhibit


def sample(filler=""):
    return ("<html><body><table><tr><td>Note</td></tr></table>"
            "<table><tr><th></th>" + filler + "<th colspan='2'>3 Months Ended March 31, 2024</th></tr>"
            "<tr><th>Net income per share</th></tr>"
            "<tr><td>Basic</td>" + filler + "<td>$</td><td>2.23</td></tr>"
            "<tr><td>Diluted</td>" + filler + "<td>$</td><td>(2.20)</td></tr>"
            "</table></body></html>")


def test_column_counter_is_independent_of_html_parser_character_offset():
    raw = sample()
    cells = scan(raw)["cells"]
    for body in (raw, "\n".join(raw.split("><")).replace("\n", ">\n<"), " " * 80 + raw):
        reader = IndependentTable(1)
        reader.feed(body)
        reader.close()
        assert reader.valid()
        assert reader.rows[-1][-1] == (2, 3, "(2.20)")
        assert exhibit(body, cells) == "verified"
    assert exhibit(raw.replace("(2.20)", "2.20"), cells) == "amount"
    assert exhibit(raw.replace("(2.20)", "(2.2)"), cells) == "amount"
    assert exhibit(raw.replace("2024", "2023"), cells) == "timing_column"
    assert exhibit(raw.replace("Basic", "Adjusted basic"), cells) == "row_label"


def test_projected_columns_must_agree_after_eliminating_empty_controls():
    cell = "<td style='display: none'></td>"
    raw = sample(cell)
    locs = [dict(r, cell=3, column=[3, 4]) for r in scan(sample())["cells"]]
    assert exhibit(raw, locs) == "markup"
    assert exhibit(raw, locs, empty_controls=True) == "verified"
    assert exhibit(raw.replace(cell, "<td></td>", 1), locs, empty_controls=True) == "display_timing_column"
    assert exhibit(raw.replace(cell, "<td style='display:none'>hidden</td>"), locs, empty_controls=True) == "markup"
    assert exhibit(raw.replace("display: none", "visibility:hidden"), locs, empty_controls=True) == "markup"
    assert exhibit(raw.replace(cell, "<td rowspan='2'></td>"), locs, empty_controls=True) == "markup"


@pytest.mark.parametrize("form,heading,match", [
    ("10-Q", "Quarter ended Sept. 30, 2024", True),
    ("10-K", "Three months ended September 30, 2024", False),
    ("10-K", "Year ended September 30, 2024", True),
    ("10-K", "Year ended 2024", False),
    ("10-Q", "Quarter and year ended September 30, 2024", False),
    ("10-Q", "Quarter ended September 30, 2024 and 2023", False),
    ("10-Q", "Quarter ended 09/30/2024", True),
])
def test_date_duration_and_conflicting_header(form, heading, match):
    assert dated([[(1, 3, heading)]], 1, [1, 2], form, "2024-09-30") is match
    assert not dated([[(1, 3, heading)]], 1, [3, 4], form, "2024-09-30")
