"""A second text ordering can add evidence, lose evidence and raise new warnings."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_native_layout as reader
from scripts.report_cn_correction_evidence import amount


def sample():
    spec = dict(grade="two_columns", digest="ref", period="20180630", code="600000", token=amount(-139416),
                prior=[1, 2], named=[1, 2], entire=False)
    cover = dict(legal=None, printed="absent")
    old = dict(readers=dict(pdfium=dict(positions=[[1], [2]], cover=cover),
                            pypdf=dict(positions=[[1]], cover=cover)), complete=True, contrary=False,
               cited=[1], source="ref", pages=2)
    body = dict(total=2, pages={"1": "-1394.16", "2": "-1,394.16"}, issues={})
    return spec, old, body


def test_reading_is_not_the_union_of_two_matches():
    a, b, c = sample()
    f = reader.check(a, b, c)
    assert f["fresh"] == [1, 2] and f["old"] == f["common"] == [1]
    c["pages"]["1"] = "1,394.16"
    f = reader.check(a, b, c)
    assert f["lost"] == [1] and f["added"] == [2]
    row = dict(paths=dict(current="a", annual="b", interim="c"), original="prior",
               code="x", cutoff="20190131", clean=True, contrary=False, cited=1)
    results = reader.assess(row, {k: f for k in "abc"})
    assert results["either"] and not results["supplement"] and not results["layout"]
    with pytest.raises(DataQualityError):
        reader.check(a, b, dict(c, issues={"1": "Fl"}))


def test_original_page_and_caption_controls_remain_binding():
    a, b, c = sample()
    c["pages"].pop("2")
    with pytest.raises(DataQualityError):
        reader.check(a, b, c)
    c["issues"]["2"] = "DeprecationError"
    assert not reader.check(a, b, c)["clean"]
    a, b, c = sample()
    b["contrary"] = True
    assert not reader.check(a, b, c)["clean"]
    b["cited"] = [1, 2]
    with pytest.raises(DataQualityError):
        reader.check(a, b, c)
