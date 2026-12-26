"""Same-accession exhibit validation and annual contexts. No external request."""
import gzip

import pytest

from scripts import capture_sec_annual_links as capture
from scripts import report_sec_annual_links as links
from scripts import report_sec_annual_terms as annual
from scripts import report_sec_periodic_eps as eps

ACC = "0000000012-24-000003"
BASE = dict(cik=12, accession=ACC, url=links.document_url(12, ACC, "main.htm"), form="10-K",
            period="2023-12-31", accepted="2024-02-20T13:15:22+00:00")
LINK = links.document_url(12, ACC, "ex13.htm")


@pytest.mark.parametrize("path,valid", [
    ("ex13.htm", True), ("./ex13.htm#part", True), (LINK, True), (links.urlsplit(LINK).path, True),
    ("#ex13.htm", False), ("main.htm", False), ("../ex13.htm", False), ("//www.sec.gov/ex13.htm", False),
    ("http://www.sec.gov/ex13.htm", False), ("ex13.htm?extra=.htm", False), ("ex13.xml", False),
    ("x%2Fex13.htm", False), (LINK.replace("003/", "004/"), False), ("bad..htm", False),
])
def test_same_accession_only(path, valid):
    assert links.reference(BASE, path) == (LINK if valid else None)


def test_annual_exhibit_number_caption_and_form_together():
    pytest.importorskip("lxml.etree")
    sample = ('<table><tr><td>Exhibit 13.1</td><td><a href="ex13.htm">Annual Report</a>'
              '</td><td>2023</td></tr></table>')
    assert links.evidence(sample, BASE)[LINK]["accepted"]
    for blob, record in ((sample, dict(BASE, form="10-Q")), (sample.replace("13.1", "130"), BASE),
                         (sample.replace("13.1", "22"), BASE), (sample.replace("Annual", "Other"), BASE),
                         (sample.replace("2023", "Previously filed"), BASE)):
        assert not links.evidence(blob, record)[LINK]["accepted"]


def test_capture_validates_identity_version_and_time(tmp_path):
    data = dict(observed_at="2024-02-20T13:15:23+00:00", body="<html>annual</html>", url=LINK, http_status=200)
    v = capture.archive(tmp_path, "SEC", capture.ENDPOINT, data, "US")
    original, proof = capture.read_version(tmp_path, LINK, BASE, v)
    assert original == data["body"] and proof["url"] == LINK
    with pytest.raises(ValueError):
        capture.document(tmp_path, LINK, BASE)
    with pytest.raises(ValueError):
        capture.archive(tmp_path, "SEC", "other", data, "US")
    for row in (dict(BASE, form="10-Q"), dict(BASE, cik=13), dict(BASE, accepted=data["observed_at"])):
        with pytest.raises(ValueError):
            capture.read_version(tmp_path, LINK, row, v)
    path = tmp_path / "raw" / (v + ".json.gz")
    path.write_bytes(gzip.compress(gzip.decompress(path.read_bytes()) + b"\n"))
    with pytest.raises(ValueError):
        capture.read_version(tmp_path, LINK, BASE, v)


def pair():
    pytest.importorskip("lxml.etree")
    header = (f'<html xmlns:ix="{eps.IX[1:-1]}" xmlns:x="{eps.XB[1:-1]}" '
              f'xmlns:g="http://fasb.org/us-gaap/2023" xmlns:c="{eps.USD[0]}">')
    main = header + f"""<x:context id="C"><x:entity>
    <x:identifier scheme="{eps.SCHEME}">0000000012</x:identifier></x:entity>
    <x:period><x:startDate>2023-01-01</x:startDate><x:endDate>2023-12-31</x:endDate></x:period></x:context>
    <x:unit id="u"><x:divide><x:unitNumerator><x:measure>c:USD</x:measure></x:unitNumerator>
    <x:unitDenominator><x:measure>x:shares</x:measure></x:unitDenominator></x:divide></x:unit></html>"""
    rows = "".join(
        f'<tr><td>{label} earnings per share</td><td>$<ix:nonFraction name="g:EarningsPerShare{label}" '
        f'id="n{i}" unitRef="u" contextRef="C" decimals="2">{v}</ix:nonFraction></td></tr>'
        for i, (label, v) in enumerate([("Diluted", "3.27"), ("Basic", "3.30")]))
    report = header + "<body>Exhibit 13 2023<table><tr><td>2023</td></tr>" + rows + "</table></body></html>"
    return main, report


def test_reference_resolution_preserves_printed_label_and_period():
    main, report = pair()
    result = annual.detail(LINK, BASE, main, report, [BASE["period"], "2022-12-31"])
    first, prior = result["terms"]
    assert first["single_duration"] and first["strict"]["common"] == first["joint_positions"] == [0]
    assert not prior["single_duration"] and not prior["joint_positions"]
    assert all(x["same"] for x in result["visible"])
    other = report.replace("Basic earnings", "Common earnings")
    term, = annual.detail(LINK, BASE, main, other, [BASE["period"]])["terms"]
    assert not term["strict"]["common"] and term["joint_positions"] == [0]
    for change in (report.replace('unitRef="u"', 'unitRef="x"'), report.replace("Exhibit 13", "Exhibit 23"),
                   report.replace("<body>", '<body><x:context id="C"/>')):
        with pytest.raises(ValueError):
            annual.detail(LINK, BASE, main, change, [BASE["period"]])
    for change, why in ((main.replace("c:USD", "c:CAD"), "wrong_unit"),
                        (main.replace("0000000012", "11"), "other_entity")):
        facts = annual.pair_facts(annual.secure_tree(change), annual.secure_tree(report), BASE)
        assert all(f["state"] == why for f in facts)
    with pytest.raises(ValueError):
        annual.secure_tree("<!DOCTYPE html>" + main)


def test_transition_requires_signed_arithmetic_dated_headings_and_visible_cells():
    etree = pytest.importorskip("lxml.etree")
    groups = [["Year ended December 31, 2022", "Year ended December 31, 2021"],
              ["$ per share", *(["As reported", "Effect of adoption", "As revised"] * 2)],
              ["Diluted earnings per common share", "3.14", "0.13", "3.27", "3.00", "0.02", "3.02"]]
    html = "<table>" + "".join("<tr><td>" + "</td><td>".join(g) + "</td></tr>" for g in groups) + "</table>"

    def read(raw, end="2022-12-31"):
        return annual.transition(etree.HTML(raw), end)

    hit, = read(html)
    assert hit["balances"] and hit["kind"] == "diluted" and hit["new"] == "3.27"
    assert not read(html.replace("0.13", "(0.13)"))[0]["balances"]
    assert not read(html, "2021-12-31") and not read(html, "2022-09-30")
    assert not read(html.replace("As revised", "Unclear"))
    assert not read(html.replace("<td>3.27", "<td hidden='1'>3.27"))


def test_previous_and_later_values_are_never_backfilled():
    prev = dict(state="unique", start="2022-01-01", end="2022-12-31", signed="3.14")
    for change, expected in ((dict(signed="3.140"), "agree"), (dict(signed="3.27"), "changed"),
                             (dict(start="2021-12-31"), "different_period"), (dict(state="missing"), "unresolved")):
        assert annual.compare_years(prev, dict(prev, **change), prev["end"]) == expected
    note = ("Accounting Standards Update (ASU) 2018-12. We adopted this ASU with retrospective "
            "application, which required revision of prior amounts.")
    assert annual.adoption_note(note)
    assert not annual.adoption_note(note.replace("2018-12", "2022-02"))
    assert not annual.adoption_note("ASU 2018-12. A different rule had retrospective application.")
