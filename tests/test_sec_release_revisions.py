"""Synthetic original announcements with competing headings and a later revision."""
from decimal import Decimal

from lxml import etree
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_release_revisions as r
from scripts.sec_revision_headings import BOTH, Cite, Section


EXAMPLE = Cite(0, "10-Q", 0, "Three Months Ended", ("2023", "2022"), ((1, 3), (3, 5)),
               ("2023-12-29", "2022-12-30"), "day",
               (Section("total", 2, ("Net loss per common share:",), BOTH),))
HTML = """<table>
<tr><td></td><td colspan="4">Three Months Ended</td></tr>
<tr><td></td><td colspan="2">2023</td><td colspan="2">2022</td></tr>
<tr><td>Net loss per common share:</td></tr>
<tr><td>Basic</td><td>$</td><td>(0.87)</td><td>$</td><td>(1.40)</td><td style="display:none"></td></tr>
<tr><td>Diluted</td><td>$</td><td>(0.87)</td><td>$</td><td>(1.40)</td></tr>
</table>"""


def parse(html=HTML):
    return r.layout(html, etree.HTML(html), EXAMPLE)


def test_keep_both_signs_when_current_and_comparative_change():
    eps = {k: {name: dict(state="unique", signed=x) for name, x in
               [("prior", "-1.40"), ("copy", "-1.42"), ("current", "-0.93")]} for k, _ in BOTH}
    first = parse()
    assert first["empty"] == 1
    cells = r.compare(first["cells"], eps)
    assert {c["precision"] for c in cells} == {2}
    assert [c["signed"] for c in cells] == ["-0.87", "-1.40"] * 2
    for kind, _ in BOTH:
        assert r.outcome(cells, kind, "previous") == "prior"
        assert r.outcome(cells, kind, "current") == "unmatched"
    eps["basic"]["copy"]["state"] = "hidden"
    with pytest.raises(DataQualityError):
        r.compare(first["cells"], eps)


@pytest.mark.parametrize("old,new", [
    ("Three Months", "Nine Months"), ("2023", "2022"), ("Net loss", "Adjusted loss"),
    ("Basic", "Diluted"), ("Basic", "CAD Basic"), ("(0.87)", "0.87%"),
    ("(1.40)", "1.4 0"), ("(0.87)", "(0.87"), ("(0.87)", "0.87)"),
    ('<td colspan="2">2023', '<td rowspan="2" colspan="2">2023'),
    ('<td colspan="2">2022', '<td colspan="3">2022'),
    ('style="display:none">', 'style="display:none">-'),
    ('<td>(0.87)', '<td style="display:none"></td><td>(0.87)'),
    ("<td>$", "<td>(</td><td>$"), ("<td>$", "<td>"),
])
def test_reject_changed_label_hidden_content_or_ambiguous_column(old, new):
    with pytest.raises(DataQualityError):
        parse(HTML.replace(old, new, 1))


def test_preserve_repeated_year_to_date_and_two_named_split_bases():
    def cell(basis, precision="day"):
        return dict(kind="diluted", role="previous", basis=basis, heading_precision=precision, agrees=["copy"])
    def outcome(*cells):
        return r.outcome(cells, "diluted", "previous")
    assert outcome(cell("continuing_only")) == "absent"
    assert outcome(cell("continuing_only"), cell("total")) == "copy"
    assert outcome(cell("ytd", "ytd"), cell("ytd_repeated", "ytd")) == "ytd_only"
    assert outcome(cell("pre_split"), cell("post_split")) == "several_bases"
    assert outcome(cell("total"), cell("total")) == "repeated"


def test_inherited_currency_requires_one_complete_cell():
    row = [(0, 2, "3.200")]
    assert Decimal(r.amount(row, (0, 2), inherited=True)["signed"]).as_tuple().exponent == -3
    with pytest.raises(DataQualityError):
        r.amount(row, (0, 2))


def test_no_reselection_after_reading():
    assert r.pin(list(r.COMPARISONS)) == r.INDICES
    assert len(r.COMPARISONS) == 7
    assert r.YTD_CHECK.dates == r.COMPARISONS[17].dates
    with pytest.raises(DataQualityError):
        r.check_headers([[(0, 4, "Three Months Ended")], [(1, 3, "2023"), (3, 5, "2022")]], EXAMPLE)
