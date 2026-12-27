"""Bound page size, query scope and issuer chronology."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_issuer_notice_directory import API, Directory, page_result, scan

QUERY = ("000123", "o", "20140701", "20140731")


def test_consistent_count_and_complete_page_only():
    assert page_result(dict(totalAnnouncement=0), QUERY, 1, None) == (0, [])
    for size, page, expected in [(1, 1, None), (121, 1, None), (30, 2, 31), (0, 5, 0), (-1, 1, None)]:
        with pytest.raises(DataQualityError):
            page_result(dict(totalAnnouncement=size), QUERY, page, expected)


def test_no_foreign_directory_scope_or_redirect(tmp_path):
    with pytest.raises(DataQualityError):
        scan(tmp_path, [QUERY], object())
    allowed = Directory(None, {"query": "q"}, 90)
    with pytest.raises(DataQualityError):
        allowed.post(API, data={"query": "unknown"}, follow_redirects=False)
    with pytest.raises(DataQualityError):
        allowed.post(API, data={"query": "q"}, follow_redirects=True)
    assert not list(tmp_path.iterdir())
