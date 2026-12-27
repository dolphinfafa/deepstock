"""Coverage bits, union counts, history-only lookup and date boundaries."""
from hashlib import sha256
import numpy as np
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_development_evidence as review


def test_little_endian_bits_and_padding_are_verified():
    data = dict(entries=["01", "02"], fields=["first", "second"], content_sha256=sha256(bytes([1, 2])).hexdigest())
    columns = review.unpack(data, 2)
    assert columns["first"].tolist() == [True, False] and columns["second"].tolist() == [False, True]
    for bad in (dict(fields=["first", "first"]), dict(entries=["01", "02", "00"]),
                dict(fields=["first", "later_open"]), dict(entries=["01", "82"],
                    content_sha256=sha256(bytes([1, 130])).hexdigest())):
        with pytest.raises(DataQualityError):
            review.unpack(dict(data, **bad), 2)


def test_issuer_month_with_more_than_one_reason_counts_once():
    matrix = {"250/mode/"+name: np.array([name == "prelisting", name == "with_positive"]) for name in review.LONG}
    for flag in ("rate", "identity", "quoted_zero", "capital"):
        matrix["250/observations/"+flag] = np.array([False, True])
    for flag in ("original_gap", "still_missing", "annual", "caution"):
        matrix["earnings/"+flag] = np.array([flag != "caution", False])
    totals = review.counters(matrix, "mode")
    assert totals["either_annual"].tolist() == [True, False]
    assert totals["annual_or_questions"].tolist() == [True, True]
    matrix["250/mode/invalid"][1] = True
    with pytest.raises(DataQualityError, match="disjoint"):
        review.counters(matrix, "mode")


def test_single_cutoff_does_not_return_retrospective_markers_or_amounts():
    term = ["current", "20191231", "20200325", "private", ["1"], None, None]
    state = ["issuer", {"1": [term], "joined": [term]}, {"1": "a", "joined": "b"}, "later"]
    v = review.visible(state, "20200331")
    assert v["1"]["computable"] and "private" not in str(v) and "later" not in str(v)
    with pytest.raises(DataQualityError):
        review.visible(state, "20200325")
    term[5] = "20200402"
    with pytest.raises(DataQualityError):
        review.visible(state, "20200331")
    doc = dict(code="x", period="20191231", published="20200325", citations=[dict(issued="20200402", path="p")])
    with pytest.raises(DataQualityError, match="Late"):
        review.documents(dict(terms=dict(current=doc)), "20200331")
