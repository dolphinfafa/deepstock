"""Proofs of physical cells and a complementary reading remain distinct."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_native_review as review


def sample():
    spec = dict(digest="file", state="insufficient", prior=[1, 13], named=[13], token="x")
    old = dict(digest="file", checked="insufficient", raw=[1, 13], named=[13], initial={"consolidated": [13]},
               cells=[], contrary=False)
    new = dict(source="file", previous="insufficient", old=[], fresh=[[1, "summary"]], different=[],
               cells=[dict(page=1, role="summary", token="x")])
    text = dict(source="file", common=[1, 13], complete=True, contrary=False)
    return spec, old, new, text


def test_different_roles_need_two_pages_and_all_readings():
    args = sample()
    result = review.positions(*args)
    assert result["combined"] and not any(result[k] for k in ("common", "either", "previous"))
    assert result["extra"] == [[1, "summary"]]
    assert not review.dual([(2, "summary"), (2, "consolidated")])
    assert not review.dual([(2, "summary"), (3, "summary")])
    assert review.dual([(2, "summary"), (3, "consolidated")])
    for n, change in [(3, dict(common=[13])), (1, dict(contrary=True)), (2, dict(different=[0])),
                      (3, dict(contrary=True)), (3, dict(complete=False))]:
        tmp = deepcopy(args)
        tmp[n].update(change)
        assert not review.positions(*tmp)["combined"]
    args[2]["fresh"] = []
    with pytest.raises(DataQualityError):
        review.positions(*args)


def test_complement_cannot_rescue_identity_or_arithmetic():
    row = dict(code="000123.SZ", cutoff="20180930", original="insufficient", annual="insufficient",
               columns=False, paths=dict(annual="a", current="c", interim="i"),
               complete=True, clean=True, contrary=False, cited=1)
    label = dict(code=row["code"], cut=row["cutoff"], primary="insufficient", annual="insufficient",
                 detail={k: dict(link="direct") for k in row["paths"]})
    docs = {k: dict(common=False, either=False, previous=k != "i", combined=True) for k in ("c", "a", "i")}
    assert review.month(row, label, docs)["added"]
    for change in [dict(clean=False), dict(contrary=True), dict(complete=False)]:
        assert not review.month(dict(row, **change), label, docs)["added"]
    for link in ("same_day", "later", "conflict", "unresolved"):
        label["detail"]["interim"]["link"] = link
        assert not review.month(row, label, docs)["added"]
    with pytest.raises(DataQualityError):
        review.month(dict(row, cutoff="20180928"), label, docs)


def test_fen_conflict_cannot_be_relabelled():
    a = dict(page=3, role="summary", token=review.amount(-189255340))
    spec = dict(code="600054", period="20120331", token=review.amount(-189253340))
    old = dict(cells=[a], contrary=True)
    new = dict(cells=[a], shared=[[11, "consolidated"]], different=[0])
    assert review.verify_visual("60913307.PDF", spec, old, new, dict(cited=[11])) == "opposing"
    with pytest.raises(DataQualityError):
        review.verify_visual("60913307.PDF", dict(spec, token=a["token"]), old, new, dict(cited=[11]))
