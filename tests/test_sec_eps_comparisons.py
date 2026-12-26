"""Validate the printed values independently and preserve unsupported explanations."""
from decimal import Decimal

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_eps_comparisons as check


def example():
    return {k: dict(prior=dict(signed="-0.15", end="2023-03-31"), copy=dict(signed="0.30")) for k in check.KINDS}


def html(template):
    etree = pytest.importorskip("lxml.etree")
    return etree.HTML(template, parser=etree.HTMLParser(no_network=True))


def sample():
    rows = "".join(f'<tr><td>{k}</td><td>$</td><td>( 0.15 )</td><td>0.45</td>'
                   f'<td><ix:nonFraction name="g:EarningsPerShare{k}">0.30</ix:nonFraction></td></tr>'
                   for k in ("Basic", "Diluted"))
    return ('<table><tr><th>Three months ended March 31, 2023</th></tr>'
            '<tr><th>Net income per common and common equivalent shares</th>'
            '<th>As Reported</th><th>Revision</th><th>As Revised</th></tr>' + rows + '</table>')


def parse(s):
    return check.layout(next(html(s).iter("table")), example())


def test_signed_readings_are_from_print_and_never_assume_a_sign():
    assert check.printed("$ ( 0.15 )") == Decimal("-0.15")
    assert check.printed(".51") == Decimal("0.51")
    for text in ("0.15)", "(0.15", "2.3 2", "0.52 0.31", "1", "-", "CNY 1.00"):
        assert check.printed(text) is None


def test_reconciliation_requires_row_role_period_labels_and_two_earlier_amounts():
    s = sample()
    hit = parse(s)
    assert hit["category"] == "revision" and set(hit["rows"]) == set(check.KINDS)
    assert all(v["exact_sum"] for v in hit["rows"].values())
    with pytest.raises(DataQualityError, match="Multiple matching"):
        parse(s.replace("Basic", "Diluted"))
    for old, changed in [("2023", "2024"), ("( 0.15 )", "0.15"),
                         ("As Reported", "As Estimated"), ("Revision", "Shares"),
                         ("per common and common equivalent shares", "per 100 shares"),
                         ("EarningsPerShareBasic", "Nonstandard"), ("0.30", "0.31")]:
        assert parse(s.replace(old, changed)) is None
    assert not parse(s.replace("0.45", "0.46"))["rows"]["basic"]["exact_sum"]
    changed = s.replace("As Reported", "As Filed 2023").replace("As Revised", "Post-adoption 2023")
    assert parse(changed)["category"] == "post_adoption"


def test_hidden_table_and_hidden_tag_do_not_corroborate():
    s = sample()
    assert parse(s.replace("<table>", '<table style="display: none">')) is None
    assert parse(s.replace("<ix:nonFraction ", '<ix:nonFraction hidden="" ')) is None


def test_split_reference_needs_an_explicit_link_and_is_never_an_adjustment_table():
    assert not check.markers("A stock split. Per share values.")["retroactive_split"]
    assert check.markers("Per share data were retroactively adjusted to reflect the stock split.")["retroactive_split"]
    assert not check.markers("Per share. Shares retroactively adjusted to reflect a stock split.")["retroactive_split"]
