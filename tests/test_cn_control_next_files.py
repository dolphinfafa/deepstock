"""A first group is pinned even when the number of files is unchanged."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_control_next_files as files


def test_first_group(monkeypatch):
    announcements = {k: dict(kind=["release"]) for k in ("a", "b", "c")}
    monkeypatch.setattr(files, "FIRST", files.pin(announcements))
    assert files.initial(dict(announcements, x=dict(kind=["allocation"]))) == announcements
    with pytest.raises(DataQualityError):
        files.initial(dict(announcements, b=dict(kind=["release", "issue"])))


def test_no_partial_or_unknown_capture(tmp_path):
    with pytest.raises(DataQualityError):
        files.acquire(tmp_path, first=False, authorization=(files.PLAN, "x", files.FIRST))
    with pytest.raises(DataQualityError):
        files.inspect(tmp_path, {})
    assert not list(tmp_path.iterdir())
