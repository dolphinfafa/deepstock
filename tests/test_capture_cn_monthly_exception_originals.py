import pytest

from deepstock.data.store import DataQualityError


from scripts.capture_cn_monthly_exception_originals import FOLDER, collect, verify


@pytest.mark.parametrize("n", [0, 2, 94, 96])
def test_offline_bound(tmp_path, n):
    with pytest.raises(DataQualityError):
        verify(tmp_path, n)
    assert not list(tmp_path.iterdir())


def test_stop_precedes_client(tmp_path):
    from scripts.capture_cn_monthly_exception_originals import ROOT
    target = tmp_path/ROOT/FOLDER
    target.mkdir(parents=True)
    (target/"refused.json").write_bytes(b"{}")
    with pytest.raises(DataQualityError):
        collect(tmp_path, 1)
