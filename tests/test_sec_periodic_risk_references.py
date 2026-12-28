"""Use the exact cited annual or retain the ambiguity, without following a URL."""
import pytest

from deepstock.data.store import DataQualityError


from scripts.report_sec_periodic_risk_references import earlier, locate, pair_view, paths, pin, tokens


URL = "https://www.sec.gov/Archives/edgar/data/11/000000001123000001/primary.htm"
A = dict(form="10-K", period="2022-12-31", filed="2023-02-18", cik=11, accepted="2023-02-17T23:00:00+00:00",
         accession="0000000011-23-000001", url=URL)
B = dict(A, period="2023-12-31", filed="2024-02-16", accepted="2024-02-16T20:30:00+00:00",
         accession="0000000011-24-000001", url="b")
Q = dict(B, period="2024-03-31", filed="2024-05-03", accepted="2024-05-03T15:20:00+00:00", form="10-Q")
TEXT = "Annual report on Form 10-K for the year ended December 31, 2022"


def test_dates_and_path_pin_one_nonlatest_annual():
    target = tokens(TEXT + " filed with the SEC on Feb. 18, 2023", [URL, URL])
    assert target["filed"] == [A["filed"]] and target["end"] == [A["period"]]
    actual = locate(target, [A, B], {URL: A})
    assert actual["annual"] == A and actual["label"] == "unique" and actual["direct"] == 1
    assert actual["retained"] and not actual["latest"] and not actual["latest_retained"]


@pytest.mark.parametrize("clause,expected", [
    ("year ended December 31, 2022", "unnamed"), ("10-K", "undated"),
    ("Form 10-K. Next year ended December 31, 2022", "undated"),
    ("10-K or Form 10-Q for period ended December 31, 2022", "undated"),
    ("Annual report " + "x"*181 + " year ended Dec 31, 2022", "undated"),
    ("Form 10-K/A for year ended Dec 31, 2022", "amendment_wording"),
    (TEXT + " as amended", "amendment_wording"), (TEXT + " filed February 16, 2024", "competing"),
    ("Annual report for period ended Feb 29, 2023", "unmatched"),
    ("Form 10-K filed on April 11, 2023", "unmatched"),
    ("Form 10\u2011K for year ended Dec. 31, 2022", "unique"),
    ("Annual Report filed with the Commission on February 16, 2024", "unique"),
])
def test_references(clause, expected):
    result = locate(tokens(clause, []), [A, B], {})
    assert result["label"] == expected and not result["retained"]
    assert bool(result["annual"]) == (expected == "unique")


def test_disagreeing_and_non_sec_routes():
    links = [URL.replace("sec.gov", "sec.gov.example"), URL.replace("https:", "file:"), "#local", "primary.htm"]
    assert not tokens(TEXT, links)["links"]
    assert locate(tokens("10-K", [URL]), [A], {})["annual"] == A
    assert locate(tokens("Form 10-K for year ended Dec 31, 2023", [URL]), [A, B], {})["label"] == "competing"
    assert locate(tokens(TEXT, []), [A, dict(B, period=A["period"])], {})["label"] == "competing"


@pytest.mark.parametrize("invalid", [dict(form="10-K/A"), dict(cik=12), dict(period=Q["period"]),
                                     dict(filed=Q["filed"]), dict(accepted=Q["accepted"])])
def test_filing_and_acceptance_strictly_before_quarterly(invalid):
    assert earlier(Q, {"b": B, "a": A, "c": dict(B, **invalid)}) == [A, B]


def test_only_wholly_inside_visible_anchors():
    body = ('<body><a href="before">X</a><span hidden><a href="h">bad</a></span>'
            '<a href="#local">R</a><a href="match">ISK</a><a href="after">Q</a></body>')
    assert paths(body, "X RISK Q", 2, 6) == ["match"]
    assert not paths(body, "X RISK Q", 2, 5)
    with pytest.raises(DataQualityError):
        paths(body, "X RISK Z", 2, 6)


def test_quarterly_pairs_link_independently():
    pair = dict(current=Q, candidates=[dict(Q, url="earlier")])
    prev = dict(source=pin(pair), status="matched", flags=dict(risk_unchanged_either=False, risk_long=False))
    row = dict(status="short", qualified=False, linked=True, sole=True, label="unique",
               latest=True, retained=True, annual=B)
    refs = {Q["url"]: row, "earlier": dict(row, annual=A, retained=False)}
    result = pair_view(pair, prev, refs)
    assert result["both"] and result["different_annual"] and not result["both_held"]
    refs["earlier"] = dict(row, label="undated", annual=None)
    assert pair_view(pair, prev, refs)["one"]
    with pytest.raises(DataQualityError):
        pair_view(pair, dict(prev, source="wrong"), refs)
