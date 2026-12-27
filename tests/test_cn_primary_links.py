"""Direct printed evidence, previous reports and public-day warnings remain distinct."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_primary_links as check

ISSUER = dict(code="600999", organization="old", period="20180930", day="20181029", status="unmarked")
A, B = "e"*64, "a"*64
NAMES = {A: {("600999", "old")}}


def cover(printed="label"):
    view = dict(printed=printed, legal=A)
    return dict(verdict="standard", layout=view, raw=view)


def test_name_hash_layers_and_competing_identities():
    proof = check.pin(A)
    assert check.block(ISSUER, cover(), proof, NAMES) == "printed"
    assert check.block(ISSUER, cover(), A, NAMES) == "name_difference"
    assert check.block(ISSUER, cover(), proof, {A: NAMES[A] | {("600999", "new")}}) == "ambiguous_issuer"
    assert check.block(ISSUER, cover("absent"), proof, NAMES) is None
    assert check.block(dict(ISSUER, status="cancelled"), cover("absent"), proof, NAMES) == "marked"
    assert check.block(ISSUER, dict(cover(), verdict="other_code"), proof, NAMES) == "other_code"


def test_another_form_disputing_the_name_vetoes_both():
    item = dict(code="600999", organization="old", period="20171231", day="20180425", path="p", role="full")
    second = dict(item, path="q", role="summary")
    directory = dict(chosen=[item, second], warnings=[])
    proof = dict(prior=["p"])
    local = {"p": dict(item, anchor=True, **cover())}
    other = dict(code=item["code"], period=item["period"], form="summary", name=B, valid=True, status="direct")
    assert check.dated(ISSUER, A, directory, proof, local, {}) == (["p"], [], ["q"])
    assert check.dated(ISSUER, A, directory, proof, local, {"q": other}) == ([], [item["period"]], [])
    assert check.dated(ISSUER, A, directory, proof, local, {"q": dict(other, name=A)}) == (["p", "q"], [], [])
    directory["warnings"] = [[item["period"], "summary", 2]]
    assert not check.dated(ISSUER, A, directory, proof, local, {})[0]


@pytest.mark.parametrize("change", [dict(day="20181029"), dict(day="20181125"), dict(organization="later"),
                                    dict(period="20180930"), dict(day="20150210", period="20141231")])
def test_invalid_earlier_links(change):
    item = dict(code="600999", organization="old", period="20171231", day="20180425", path="p", role="full")
    with pytest.raises(DataQualityError):
        check.dated(ISSUER, A, dict(chosen=[dict(item, **change)], warnings=[]), {"prior": []}, {}, {})


def test_keep_all_versions_and_field_warnings():
    docs = {"p": {"identity": "direct"}, "q": {"identity": "name_only"}}
    field = dict(warnings=["units"], paths={"exact": ["p", "q"]})
    case = dict(code=ISSUER["code"], cutoff="20181031", normal=True, fields={"current": field},
                tests=dict(same=True, linked=False, previous_dispute=False, unique=False, sole=False))
    findings = {"q": dict(routes={k: True for k in check.MODES}, result="earlier")}
    result = check.review(case, docs, findings)
    assert result["resolved"]["combined"] and not result["fields"] and not result["single"]
    findings["q"]["routes"]["combined"] = False
    assert check.review(case, docs, findings)["reasons"] == ["earlier"]
