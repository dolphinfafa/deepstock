"""A cover must have been held already, with no change in digest or conclusion."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_existing_anchor as check


def test_no_new_or_displaced_file(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "stores", lambda _: ())
    for value in (None, (tmp_path, check.SOURCE)):
        monkeypatch.setattr(check, "resolve", lambda *args: value)
        with pytest.raises(DataQualityError, match="cover assignment"):
            check.original(tmp_path)
    monkeypatch.setattr(check, "resolve", lambda path, _: (tmp_path, "foreign") if path == check.OLD else None)
    with pytest.raises(DataQualityError, match="cover assignment"):
        check.original(tmp_path)


def test_no_publication_if_validity_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "original", lambda _: dict(record=dict(valid=True)))
    with pytest.raises(DataQualityError, match="reading changed"):
        check.report(tmp_path, save=True)
    assert not list(tmp_path.iterdir())
