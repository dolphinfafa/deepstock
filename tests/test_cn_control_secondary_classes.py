"""Class sums and differences remain separate."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_control_secondary_classes as check


def test_distinct_offsets_and_total_issuance():
    fields = [None]*4+["100.0\u4e07\u80a1", "", "50.000\u4e07\u80a1", "25.000\u4e07\u80a1", "24.999\u4e07\u80a1"]
    issued, readings = check.amounts(fields)
    assert readings == dict(sum=750000, difference=750010)
    record = check.tests(issued, readings, dict(a=dict(issued=issued, open=750005),
                                                b=dict(issued=issued-1, open=750000)))
    assert record["tests"]["sum"]["near"] == {"a": 5}
    assert record["tests"]["difference"]["near"] == {"a": -5}
    assert record["issued"] == ["a"]
    fields[-1] = "24.994\u4e07\u80a1"
    with pytest.raises(DataQualityError):
        check.amounts(fields)


def test_incompatible_issues_and_distinct_tolerances():
    a = 10000, dict(sum=5000, difference=5000)
    b = 10000, dict(sum=6000, difference=6000)
    assert check.movement(a, b, dict(x=1011)) == dict(sum=["x"], difference=[])
    with pytest.raises(DataQualityError):
        check.movement(a, (11000, b[1]), dict(x=1000))
