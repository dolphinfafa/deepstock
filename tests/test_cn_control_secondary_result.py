"""Prevent pooling single-day rounded fits across incompatible positions."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_control_secondary_ledger as report


def test_two_overlapping_days_do_not_automatically_give_one_match():
    def row(offset):
        return dict(matches={"a": dict(first=[offset], wide=[0], second=[], float=[-1])}, edges=[])
    results = report.stats([row(1), row(2)])
    assert results["first"]["any"] == 2 and not results["first"]["common"]
    assert results["wide"]["common"] == [["a", 0]] and results["wide"]["center"] == 2
    assert results["float"]["common"] == [["a", -1]]
    assert not results["second"]["any"]


def test_independent_float_edge_and_center():
    dates = {d: dict(published=z[0], opened={str(i): i for i in report.OFFSETS}) for d, z in report.DATED.items()}
    raw = report.fixed(dates)
    values = {k: dict(first="edge" if k[1] == 4 else "out", wide="out", second="out") for k in raw}
    checked = report.matches(raw, values, -1)
    assert all(group["first"] == [4] and group["float"] == [-1] for group in checked.values())
    dates["20140307"]["opened"].pop("0")
    with pytest.raises(DataQualityError):
        report.fixed(dates)
