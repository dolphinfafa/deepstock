"""Public file assignment and version integrity. Never fill a missing issuer in the historic directory."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_printed_earlier_reports as archive


def test_every_counterpart_has_the_recorded_public_date_and_code(monkeypatch):
    actual = archive.counterparts()
    assert len(actual) == 25 and all(k[10:20].replace("-", "") == v["day"] for k, v in actual.items())
    assert all(v["organization"] and v["code"] and v["period"] < v["day"] for v in actual.values())
    monkeypatch.delitem(archive.PATHS, next(iter(archive.PATHS)))
    with pytest.raises(DataQualityError):
        archive.counterparts()


def test_do_not_reclassify_new_documents_as_old(tmp_path, monkeypatch):
    new = tmp_path / archive.NEW
    monkeypatch.setattr(archive, "stores", lambda _: [new, tmp_path])
    visible = []
    monkeypatch.setattr(archive, "resolve", lambda p, roots: visible.extend(roots))
    with pytest.raises(DataQualityError):
        archive.available(tmp_path)
    assert visible == [tmp_path] * 25
