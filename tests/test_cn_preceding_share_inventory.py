"""Previous all-category coverage is distinct from a title or category match."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_preceding_share_inventory as prior


def test_early_coverage_ends_on_day_before_the_existing_window(monkeypatch):
    data = dict(host="server", days=[[c, x, y] for c, (_, x, y) in prior.SCOPE.items()],
                existing={c: "org"+c for c in prior.SCOPE})
    monkeypatch.setattr(prior, "PUBLIC", prior.pin(data))
    assignments = prior.days(data)
    assert len(assignments) == 8 and assignments[0][2:] == ["20120101", "20121231"]
    assert assignments[1][2:] == ["20130101", "20130316"]
    assert assignments[-1][2:] == ["20200101", "20200624"]
    data["days"].pop()
    with pytest.raises(DataQualityError):
        prior.days(data)


def test_cap_category_results_do_not_complete_a_directory():
    assert prior.overlaps("002357", "20130316", "20130317", False)
    assert not prior.overlaps("002357", "20130317", "20130320", False)
    assert not prior.overlaps("002357", "20130316", "20130317", True)
    assert not prior.overlaps("601127", "20180101", "20181231", False)
    with pytest.raises(DataQualityError):
        prior.overlaps("601126", "20190528", "20180528", False)
