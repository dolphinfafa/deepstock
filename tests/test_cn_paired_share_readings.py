"""Native page terms are search locations, never a share, time, or class assertion."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_paired_share_readings import VERSIONS, counts, index


def packet(a, b):
    return dict(readers=VERSIONS, pages=dict(pdfium=a, pypdf=b), issues=dict(pdfium=[], pypdf=[]))


def test_native_unrestricted_label_does_not_also_mean_restricted():
    free = ["\u65e0\u9650\u552e\u6d41\u901a\u80a1", "\u65e0\u9650\u552e\u6761\u4ef6\u80a1\u4efd", "\u65e0\u9650\u552e\u6761\u4ef6\u7684\u6d41\u901a\u80a1"]
    view = index(packet(free, free))
    assert len(view["pages"]) == view["identical"] == 3
    assert all(f["both"] == ["unrestricted"] for f in view["pages"].values())
    actual = "\u6709\u9650\u552e\u6761\u4ef6\u80a1\u4efd  \u4eba\u6c11\u5e01\u666e\u901a\u80a1  \u80a1\u4efd\u603b\u6570"
    changed = index(packet([actual], [actual.replace(" ", "")]))
    assert changed["pages"]["1"] == dict(both=["local", "restricted", "total"], single=[], equal=True)


def test_missing_pages_conflicts_and_empty_readings_survive():
    sample = index(packet(["\u65e0\u9650\u552e\u6d41\u901a\u80a1", "\u603b\u80a1\u672c", ""], ["\u6709\u9650\u552e\u6d41\u901a\u80a1"]))
    assert not sample["clean"] and sample["blank"] == 2 and sample["identical"] == 0
    assert sample["pages"]["1"]["single"] == ["restricted", "unrestricted"]
    assert not sample["pages"]["1"]["both"] and sample["pages"]["2"]["single"] == ["total"]
    assert not counts(dict(records={"file": sample}))["terms"]


def test_reported_reader_issues_and_changed_versions_are_not_hidden():
    v = packet(["H\u80a1"], ["H\u80a1"])
    v["issues"]["pypdf"] = [[1, "error"]]
    assert not index(v)["clean"]
    with pytest.raises(DataQualityError):
        index(dict(v, readers=VERSIONS[::-1]))
