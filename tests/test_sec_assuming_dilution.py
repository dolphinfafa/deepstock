"""Two dated EPS columns with an independent grid, a signed tag in every position and strict original controls."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_assuming_pair as follow
from scripts import report_sec_periodic_eps as eps
from scripts import sec_assuming_dilution as h

SOURCE = dict(cik=773840, form="10-Q", period="2024-06-30")


def make():
    lines = [
        f'<html xmlns:ix="{eps.IX[1:-1]}" xmlns:x="{eps.XB[1:-1]}" xmlns:c="{eps.USD[0]}"'
        ' xmlns:us-gaap="http://fasb.org/us-gaap/2024"><body>',
        '<ix:nonNumeric name="dei:EntityCentralIndexKey">773840</ix:nonNumeric>',
        '<ix:nonNumeric name="dei:DocumentPeriodEndDate">2024-06-30</ix:nonNumeric>',
        '<ix:nonNumeric name="dei:DocumentType">10-Q</ix:nonNumeric>',
        '<x:unit id="usdPerShare"><x:divide><x:unitNumerator><x:measure>c:USD</x:measure></x:unitNumerator>'
        '<x:unitDenominator><x:measure>x:shares</x:measure></x:unitDenominator></x:divide></x:unit>',
    ]
    for j in range(4):
        y, month = 2024 - j % 2, "04" if j < 2 else "01"
        lines.append(f'<x:context id="c{j}"><x:entity><x:identifier scheme="{eps.SCHEME}">773840</x:identifier>'
                     f'</x:entity><x:period><x:startDate>{y}-{month}-01</x:startDate>'
                     f'<x:endDate>{y}-06-30</x:endDate></x:period></x:context>')
    lines.extend("<div>" + t + "</div>" for t in h.HEAD)
    lines.append("<div><table>")
    for n, row in enumerate(h.heading(2024)):
        lines.append("<tr>")
        for a, b, value in row:
            span = ' rowspan="2"' if n == 1 and a == 0 else ""
            lines.append(f'<td colspan="{b-a}"{span}>{value}</td>')
        lines.append("</tr>")
    for title in ("Product sales", "Net sales", "Net income attributable to Honeywell"):
        lines.append(f'<tr><td colspan="3">{title}</td><td colspan="21">871</td></tr>')
    for i, (kind, label) in enumerate(h.LABELS.items()):
        lines.append(f'<tr><td colspan="3">{label}</td>')
        for j in range(4):
            if j:
                lines.append('<td colspan="3"></td>')
            lines.append(f'<td>$</td><td><ix:nonFraction name="us-gaap:EarningsPerShare{kind.title()}" '
                         f'unitRef="usdPerShare" contextRef="c{j}" decimals="2" scale="0" '
                         f'id="e-{i}-{j}">{j+1}.{4-i}0</ix:nonFraction></td><td></td>')
        lines.append("</tr>")
    return "".join(lines) + "</table></div></body></html>"


def read(raw):
    pytest.importorskip("lxml.etree")
    return h.verify(raw, SOURCE)


def cells(j):
    return [dict(end=f"{2024-j}-06-30", amount=h.token(f"{1+j}.{4-i}0"), kind=k, form="10-Q")
            for i, k in enumerate(h.KINDS)]


def test_empty_heading_corner_is_only_a_label_and_complete_previous_positions_are_retained():
    raw = make()
    parsed = read(raw)
    reader = h.IndependentTable(0)
    reader.feed(raw)
    reader.close()
    assert reader.invalid == {"rowspan"}
    for k in (0, 1):
        result = h.compare(*parsed, SOURCE, cells(k))
        assert result["column"] == 4 + 6*k and result["retained"]["common"] == []
        assert result["retained"]["positions"] == {"basic": [[0, 7, 1+k]], "diluted": []}
        assert result["verified"]["diluted"][1] == 5+k
    assert len(parsed[0]["entries"]) == 8


@pytest.mark.parametrize("a,b", [
    ('rowspan="2"', 'rowspan="1"'), ('rowspan="2">', 'rowspan="2">('),
    ('rowspan="2">', 'rowspan="2" hidden="hidden">'), ("Six Months", "Three Months"), ("2023</td>", "2024</td>"),
    ("Net sales", "Class B basic"), ("Basic\"", "Diluted\""), ("assuming dilution", "basic and diluted"),
    ("assuming dilution", "weighted average diluted shares"), ("Honeywell", "Other"), ("Unaudited", "Audited"),
    ("$</td>", "$-</td>"), ("$</td>", "$</td>-)"), ("$</td>", "EUR</td>"),
    ('contextRef="c0"', 'contextRef="c2"'), ('contextRef="c3"', 'contextRef="c1"'),
    ('decimals="2"', 'decimals="0"'), ('scale="0"', 'scale="0" sign="-"'),
    ('id="e-1-3"', 'id="e-0-3"'), ('id="e-0-0"', 'id="e-0-0" style="opacity:0"'),
    ("1.40", "1.4"), ("c:USD", "c:CAD"), ("773840</x:", "0001</x:"), ("10-Q</ix:", "10-Q/A</ix:"),
    ("2024-04-01", "2024-03-31"), ("<table>", '<table aria-hidden="true">'),
    ("<body>", '<body style="visibility:hidden">'), ("<table>", '<table><tr><td><table></table></td></tr>'),
    ("<td>$", '<td disabled="disabled">$'),
])
def test_shifts_mismatches_hidden_text_and_negative_controls(a, b):
    raw = make()
    assert a in raw
    with pytest.raises(DataQualityError):
        read(raw.replace(a, b, 1))


def test_ambiguous_duplicate_statement():
    raw = make()
    raw = raw.replace("</body>", raw[raw.index("<div>"):raw.index("</body>")] + "</body>")
    with pytest.raises(DataQualityError):
        read(raw)


def test_another_value_in_the_filing_cannot_supply_a_second_vote():
    parsed = read(make())
    changed = cells(1)
    changed[1]["amount"] = changed[0]["amount"]
    with pytest.raises(DataQualityError):
        h.compare(*parsed, SOURCE, changed)
    altered = deepcopy(parsed[2])
    altered.append(dict(altered[0], signed="700"))
    with pytest.raises(DataQualityError):
        h.compare(*parsed[:2], altered, SOURCE, cells(0))


def test_issuer_versions_and_amendment_control():
    originals = [dict(SOURCE, period=end, accession=str(i)) for i, end in enumerate(h.DATES)]
    rows = [dict(r, filing_date=r["period"][:4] + "-07-15", report_date=r["period"]) for r in originals]
    follow.check_originals(rows, originals)
    for other in (rows[0], dict(rows[1], form="10-Q/A"), dict(rows[0], accession="alt")):
        with pytest.raises(DataQualityError):
            follow.check_originals([*rows, other], originals)


def test_even_zero_processing_time_cannot_change_the_late_filing():
    filing = dict(accepted="2024-07-25T13:38:50+00:00", filed="2024-07-25")
    evidence = dict(session="2024-07-25", signed=True, timed_page=True, verified=False, bound=None,
                    possible=False, notice_joint=None, table_joint=None, sec=[8776, 8776], release=[8940, 9000])
    verdict = follow.window(filing, evidence)
    assert not verdict["timely"] and verdict["raw_delay"] == 2330 and verdict["delay"] == 4130
    for changed in (dict(evidence, possible=True), dict(evidence, signed=False), dict(evidence, table_joint=[1, 1])):
        with pytest.raises(DataQualityError):
            follow.window(filing, changed)
