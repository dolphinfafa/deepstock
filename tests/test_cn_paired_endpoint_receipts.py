"""Separate public measurements by issuer, document, dates, field and column."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_paired_endpoint_receipts import compare, imprint, register


def test_endpoint_receipt_has_separate_precise_and_coarse_identities():
    def key(n, name="open", side="after"):
        return imprint("600000", "20201101", "111", side, name, n)
    assert key(100000)[0] != key(100001)[0] and key(100000)[1] == key(100001)[1]
    assert key(100000)[1] != key(100000, "limited")[1] != key(100000, "limited", "before")[1]
    assert key(0)[0] != key(1)[0]
    with pytest.raises(DataQualityError):
        key(-1)


def test_no_retroactive_activation():
    old = dict(limited=2, issued=10, open=8)
    new = dict(limited=1, issued=10, open=9)
    assert compare(old, new) == ["issued"]
    def check(cut, dates):
        return register("600000", cut, "11", "20201011", "report", dates, [old, new])
    item = check("20201012", ["20191231", "20200630"])
    assert item["claims"]["before"]["open"] != item["claims"]["after"]["open"]
    with pytest.raises(DataQualityError):
        check("20201011", None)
    with pytest.raises(DataQualityError):
        check("20201015", ["20191231", "20201012"])
