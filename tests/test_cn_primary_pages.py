"""Distinguish a second engine, another page, a coarse amount and a dissenting reading."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_primary_pages as pages

P, Q, S = "1"*64, "2"*64, "3"*64


def read(value=P, step=1, page=3, split=False):
    return dict(printed=value, step=step, page=page, column=0, factor=100, split=split)


def review(a, b, prior=None, common=None):
    extra = dict(common=common or [], readers={}, conflict=False, prior_conflict=False)
    return pages.reconcile([a, b], extra, prior, {"value": None})


def test_unopposed_needs_a_shared_position_or_original():
    left, right = [read()], [read(split=True)]
    assert review(left, right)["current"] == P
    assert not review(right, right)["current"]
    assert review(left, [])["single"]
    assert review(left, [read(page=5)])["current"] is None
    assert review([], [], common=[[7, "fiscal", P, None]])["current"] == P
    assert review([], [], prior={"value": Q, "pages": [6, 9]})["current"] == Q
    assert not review([read(step=100)], [read(step=100)])["current"]


def test_opposing_reader_or_earlier_dispute_stays_out():
    old = dict(value=Q, pages=[7, 51])
    different = review([read()], [], old)
    assert different["opposing"] and not different["current"]
    with pytest.raises(DataQualityError):
        review([read()], [read(Q)])
    source = dict(source=S, value=None, notes=["earlier_dispute"])
    result = pages.update(source, dict(source=S, **different))
    assert result is source
    with pytest.raises(DataQualityError):
        pages.update(dict(source, value=P), dict(source=S, **review([], [], old)))
    result = pages.update(source, dict(source=S, **review([], [], old)))
    assert result["value"] == Q and result["notes"] == source["notes"] and source["value"] is None


def test_registered_pages_must_refer_to_the_same_filing():
    key = ["600001", "20181231", "20190409", S]
    old = dict(source="https://example.invalid/full.pdf", period=key[1], publication=key[2], symbol="600001.SH",
               document_sha256=S, first_page="3", second_page="60", basis="paired_tables", amount_sha256=P)
    assert pages.check_previous("full.pdf", key, old)["value"] == P
    for bad in (dict(old, document_sha256=P), dict(old, publication="20190410"),
                dict(old, second_page="3"), dict(old, symbol="600002.SH")):
        with pytest.raises(DataQualityError):
            pages.check_previous("full.pdf", key, bad)
