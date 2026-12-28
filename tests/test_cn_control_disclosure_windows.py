"""Original, unfiltered, and first checks are distinct."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_control_disclosure_windows as mod


def test_anchor_equality_requires_each_complete_entry():
    records = {str(i): [i, "day"] for i in range(9)}
    expected = {str(i): mod.pin(records[str(i)]) for i in range(8)}
    mod.compare(records, expected)
    for old, new in ((records, {**expected, "8": mod.pin(records["8"])}),
                     ({**records, "5": [5, "different"]}, expected), ({"0": records["0"]}, expected)):
        with pytest.raises(DataQualityError):
            mod.compare(old, new)


def test_no_request_without_the_confirmed_inventories(tmp_path):
    for flag, key in [(True, (mod.LOCAL, mod.ORIGINAL)), (0, (mod.ORIGINAL, mod.LOCAL))]:
        with pytest.raises(DataQualityError):
            mod.acquire(tmp_path, first=flag, authorization=key)
    assert not list(tmp_path.iterdir())


def test_prior_stop_is_final(tmp_path, monkeypatch):
    directory = tmp_path / mod.ROOT / "complete"
    directory.mkdir(parents=True)
    (directory / "refused.json").touch()
    monkeypatch.setattr(mod, "verified", lambda _: ([], {}))
    with pytest.raises(DataQualityError, match="refusal"):
        mod.collect(tmp_path, first=True)
