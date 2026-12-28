"""Only matching earlier public receipts are accepted."""
import pytest

from deepstock.data.store import DataQualityError

from scripts.cn_control_next_windows import SCOPE, acquire, compare, pin


def test_exact_anchor_and_interval():
    assignment = ["002563", "o", "20150326", "20150430"]
    anchors = {"p": ["002563", "20150430", pin([1])], "outside": ["002563", "20150325", pin([2])]}
    compare({"p": [1]}, anchors, assignment)
    for rows in [{}, {"p": [2]}]:
        with pytest.raises(DataQualityError):
            compare(rows, anchors, assignment)


def test_first_requires_original_full_statement():
    c, start, stop = SCOPE[0]
    with pytest.raises(DataQualityError):
        compare({}, {}, [c, "o", start, stop])


def test_unconfirmed_request_does_not_start(tmp_path):
    with pytest.raises(DataQualityError):
        acquire(tmp_path, first=True, authorization=None)
    assert not list(tmp_path.iterdir())
