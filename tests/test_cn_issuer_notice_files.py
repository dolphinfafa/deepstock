"""Check the fixed notice PDF limits independently of any network access."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_issuer_notice_files import EACH, LIMIT, acquire, receipts, size


def test_no_archive_extension_without_approved_selection(tmp_path):
    assert size({str(i): [EACH] for i in range(5)}) == LIMIT
    for items in ([0], [EACH+1], [EACH]*6):
        with pytest.raises(DataQualityError):
            size({str(i): [s] for i, s in enumerate(items)})
    with pytest.raises(DataQualityError):
        acquire(tmp_path, "folder", "request")
    with pytest.raises(DataQualityError):
        receipts(tmp_path, {}, object())
    assert not list(tmp_path.iterdir())
