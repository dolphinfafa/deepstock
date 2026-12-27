import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_advanced_evidence as study


TOKEN = "a" * 64
KEY = "b" * 64


def fixture():
    part = dict(status="same", paths=["document"], shared=True, different=False, repeated=True,
                publisher="direct", title="unmarked", warnings=[])
    term = dict(exact=part, first=part, latest=part, visible=[["20180312", "document", "unmarked"]])
    case = ["000001.SZ", "20180430", "advanced_period", KEY, "all_sole",
            {"current": ["20171231", "20180312", TOKEN, "sole", ["document"]]}]
    row = dict(issuer=case[0], cutoff=case[1], history=case[2], version=case[3], degree=case[4],
               roles=dict(current=term), warning=None, notice=False, **{flag: True for flag in study.FLAGS})
    return row, case


def test_distinct_terms_conserve_the_same_receipt_even_if_used_in_several_months():
    row, case = fixture()
    later = dict(row, cutoff="20180531")
    other = case.copy()
    other[1] = later["cutoff"]
    totals = study.distinct([row, later], [case, other])
    assert totals["current"] == totals["all"] == dict(total=1, status={"same": 1}, repeated=1)
    result = study.profile([row, later])
    assert result["unmarked_repeated"] == dict(months=2, states=1, issuers=1, cutoffs=2)
    assert result["direct_only"] == result["annual_current"] == result["current"] == 2
    assert study.fields([row["roles"]["current"]])["exact"]["repeated"] == 1
    later["roles"] = dict(current=dict(exact=dict(status="different")))
    with pytest.raises(DataQualityError):
        study.distinct([row, later], [case, other])


def test_a_lookup_carries_all_visible_versions_and_earlier_anchors_without_signed_amounts():
    row, case = fixture()
    term = row["roles"]["current"]
    term["visible"].append(["20180401", "revised", "revised"])
    documents = {"document": dict(value=TOKEN, pages=[5, 43], anchors=["anchor"]),
                 "revised": dict(value=TOKEN, pages=[43], anchors=[]),
                 "anchor": dict(value=None, pages=[], anchors=[])}
    packet = dict(records=[row], papers=documents)
    result = study.lookup(packet, *case[:2])
    assert result["sources"].keys() == documents.keys()
    assert result["sources"]["document"]["pages"] == [5, 43]
    assert all("value" not in r for r in result["sources"].values())
    assert documents["document"]["value"] == TOKEN
    with pytest.raises(DataQualityError):
        study.lookup(packet, "000002.SZ", case[1])
    with pytest.raises(DataQualityError):
        study.lookup(dict(packet, records=[row, row]), *case[:2])


@pytest.mark.parametrize("arguments", [dict(symbol="000001.SZ"), dict(cutoff="20180430")])
def test_one_date_and_one_symbol_are_required_for_the_lookup(arguments):
    with pytest.raises(DataQualityError, match="together"):
        study.report(None, **arguments)
