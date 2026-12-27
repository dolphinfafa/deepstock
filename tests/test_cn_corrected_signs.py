"""Cutoff dates, sign changes and the opposite contribution of a prior interim."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_corrected_signs as review


def pair():
    term = dict(match="same", first="same", last="same", different=False, after=False)
    revised = dict(term, last="different", different=True, after=True, exact=["a"], first_paths=["a"], last_paths=["b"])
    r = dict(code="000001.SZ", normal=True, cutoff="20190531",
             terms=dict(annual=dict(period="20181231", publication="20190428", added=True,
                                    days=["20190428", "20190501"], series=["a", "b"]), interim={}, current={}))
    x = dict(proof=review.pin(r), terms=dict(annual=revised, interim=term.copy(), current=term.copy()))
    return r, x


def test_signed_components_require_full_integers_and_the_observation_day_is_excluded():
    cells = dict(annual=65, current=50, interim=-30)
    assert review.signed_total(cells) == 145
    for bad in (dict(cells, annual=True), dict(cells, current=0.1), dict(cells, other=0), {}):
        with pytest.raises(DataQualityError):
            review.signed_total(bad)
    r, x = pair()
    sample, counts = review.cases([r], [x])
    assert counts == {"same_different": 1} and sample[0]["change"] == "later_change"
    for bad in (dict(days=["20190428", r["cutoff"]]), dict(added=False), dict(publication="20190427")):
        row = dict(r, terms=dict(r["terms"], annual=dict(r["terms"]["annual"], **bad)))
        with pytest.raises(DataQualityError, match="chronology"):
            review.cases([row], [dict(x, proof=review.pin(row))])
    x["terms"]["current"].update(x["terms"]["annual"])
    with pytest.raises(DataQualityError, match="Multiple"):
        review.cases([r], [x])


def test_exercise_loss_formula_and_reversed_chronology():
    r, x = pair()
    (a,), _ = review.cases([r], [x])
    cells = dict(annual=10, current=-1, interim=9)
    result = review.compare(a, cells, {"a": 10, "b": -3})
    assert result["original"] == "zero" and result["final"] == "negative"
    assert review.subset([result])["fields"] == {"positive_negative": 1}
    result = review.compare(dict(a, role="interim"), cells, {"a": 9, "b": -4})
    assert result["versions"][1]["delta"] == review.amount(13)
    assert result["final"] == "positive" and review.subset([result])["altered"] == 1
    x["terms"]["annual"].update(match="different", first="different", last="same")
    (b,), _ = review.cases([r], [x])
    assert b["change"] == "later_matches"
    assert review.compare(b, cells, {"a": -22, "b": 10})["earliest"] == "negative"
    for bad in (b, dict(a, days=["20190428", r["cutoff"]])):
        with pytest.raises(DataQualityError):
            review.compare(bad, cells, {"a": 10, "b": 1})


def test_reconstructs_only_last_strictly_prior_record_for_every_role():
    cells = dict(current=35, annual=-10, interim=1)
    terms, index = {}, {}
    values = {review.amount(v): v for v in cells.values()}
    for key, value in cells.items():
        token = review.amount(value)
        period = dict(current="20200331", annual="20191231", interim="20190331")[key]
        terms[key] = dict(period=period, publication="20200429", amount=token, added=True)
        index["a", period, "joined"] = [["20200429", token, ["2"]], ["20200430", "other", ["1"]]]
    row = dict(terms=terms, code="a", cutoff="20200430", total=review.amount(24))
    assert review.check_terms(row, index, values) == cells
    for change in (dict(cutoff="20200501"), dict(total=review.amount(26))):
        with pytest.raises(DataQualityError):
            review.check_terms(dict(row, **change), index, values)
