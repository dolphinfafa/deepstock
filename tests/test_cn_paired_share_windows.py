"""All-category public records stay attached to their original issuer and date window."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_paired_share_windows import SUMMARY, acquire, check


def row(code="603421", stamp="20200826", path=SUMMARY):
    return [code, path, "label", 0, 1, "key", stamp, "dated"]


def test_summary_directory_requires_a_second_dated_publication():
    assignment = ("603421", "key", "20200817", "20201023")
    other = row(stamp="20200828", path="finalpage/2020-08-28/1202222222.PDF")
    check([row(), other], assignment, {})
    for papers in ([row()], [other], [row(), row()], [row(), other[:-1] + ["metadata"]],
                   [row(), [*other[:6], "20201024", "dated"]], [row(), ["603422", *other[1:]]]):
        with pytest.raises(DataQualityError):
            check(papers, assignment, {})


def test_original_report_cannot_disappear_in_unfiltered_query():
    assignment = ("603813", "key", "20200817", "20201023")
    originals = {"603813": {"anchors": ["full"]}}
    check([row(code="603813", path="full")], assignment, originals)
    with pytest.raises(DataQualityError, match="missing"):
        check([row(code="603813", path="abbreviated")], assignment, originals)


def test_inexact_scope_stops_before_any_network_client(tmp_path):
    with pytest.raises(DataQualityError, match="scope"):
        acquire(tmp_path, first=True, authorization=None)
    assert not list(tmp_path.iterdir())
