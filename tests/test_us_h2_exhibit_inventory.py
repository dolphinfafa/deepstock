"""No URL inference or trading-symbol propagation across contexts, rows or legal issuers."""
import pytest

from scripts.report_us_h2_exhibit_inventory import attachments, classify_link, exhibit_number, parse, securities

PRIMARY = "https://www.sec.gov/Archives/edgar/data/1/000100000001000001/base.htm"


def test_actual_same_accession_document_required():
    assert classify_link(PRIMARY, "ex99.htm#first") == ("same", "ex99.htm")
    assert classify_link(PRIMARY, PRIMARY.replace("base", "release")) == ("same", "release.htm")
    for ref in ("../2/a.htm", "//www.sec.gov.evil.test/info.htm", "x.txt?foo=1", "javascript:alert(1)",
                "#a", "x%2fy.htm", PRIMARY, "x.pdf", "https://www.sec.gov/Archives/edgar/data/2/a.htm"):
        assert classify_link(PRIMARY, ref)[1] is None
    assert exhibit_number("EXHIBIT 99.2 News release") == "2"
    assert not exhibit_number("ex99.999 description")


def test_duplicate_links_and_ambiguous_rows():
    pytest.importorskip("lxml.etree")
    page = parse("""<table>
    <tr><td><a href="one.htm">99.1</a></td><td><a href="one.htm">Press release</a></td></tr>
    <tr><td>99.2</td><td><a href="two.htm">Statement</a><a href="three.htm">Second</a></td></tr>
    <tr hidden><td>99.3</td><td><a href="hidden.htm">Press release</a></td></tr>
    <tr><td>10.1</td><td><a href="terms.htm">Employment agreement</a></td></tr>
    </table><a href="ex991.htm">See link</a>""")
    files = attachments(page, PRIMARY)["documents"]
    assert files["one.htm"]["status"] == "label" and files["one.htm"]["release"]
    assert len(files["one.htm"]["uses"]) == 2 and "hidden.htm" not in files
    assert files["two.htm"]["status"] == files["three.htm"]["status"] == "competing"
    assert files["terms.htm"]["status"] == "agreement" and files["ex991.htm"]["status"] == "unverified"


def test_combine_only_visible_declared_common_stocks_in_the_same_context():
    pytest.importorskip("lxml.etree")
    page = """<xbrli:context id="c"><xbrli:identifier>0000000123</xbrli:identifier></xbrli:context>
    <ix:nonnumeric name="dei:EntityCentralIndexKey" contextref="c">0000000123</ix:nonnumeric>
    <table><tr><td><ix:nonnumeric name="dei:TradingSymbol" contextref="c">EXM</ix:nonnumeric></td>
    <td><ix:nonnumeric name="dei:Security12bTitle" contextref="c">Common stock</ix:nonnumeric></td>
    <td><ix:nonnumeric name="dei:SecurityExchangeName" contextref="c">NASDAQ</ix:nonnumeric></td></tr></table>"""
    assert securities(parse(page), 123)["symbols"] == ["EXM"]
    assert not securities(parse(page), 124)["symbols"]
    for a, b in [("Common stock", "Preferred shares"), ("<tr>", "<tr hidden>"), ("NASDAQ", "Foreign"),
                 ("</td>\n    <td>", "</td></tr><tr><td>"), (">EXM<", ">EXM Notes<"),
                 ('contextref="c">Common', 'contextref="d">Common')]:
        assert not securities(parse(page.replace(a, b)), 123)["symbols"]
