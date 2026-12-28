import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_monthly_priority_lots as audit
from scripts.cn_monthly_minute_source import CLOCK


def test_exact_old_codes_and_ranges(tmp_path):
    jobs = audit.jobs()
    assert len(jobs) == 6 and audit.pin(jobs) == audit.REQUESTS
    assert jobs[2][1][:3] == ["600252", "20120131", "20120131"]
    assert jobs[-1][1][:3] == ["000043", "20120130", "20120131"]
    assert audit.parse(jobs[0][1], b"[]") == {}
    assert len({audit.locate(tmp_path, r) for pair in jobs for r in pair}) == 12
    with pytest.raises(DataQualityError):
        audit.locate(tmp_path, jobs[-1][1][:-1]+["https://example.org/"])
    with pytest.raises(DataQualityError):
        audit.capture(tmp_path, stage=1, authorization=None)


@pytest.mark.parametrize("shares,lots,result,tie", [
    (149, 1, "both", False), (150, 2, "nearest", True), (150, 1, "floor", True),
    (250, 2, "both", True), (170, 3, "neither", False), (199, 2, "nearest", False),
])
def test_exact_presentation(shares, lots, result, tie):
    record = audit.display("s", "t", shares)
    assert record["tie"] is tie
    assert audit.matches(record, audit.digest("s", "t", lots)) == result
    assert audit.matches(record, None) == audit.matches(None, record) == "absent"
    assert audit.matches(record, audit.digest("z", "t", lots)) == "neither"


@pytest.mark.parametrize("value", [-1, True, 1.25, "42"])
def test_wrong_lot_unit(value):
    with pytest.raises(DataQualityError):
        audit.digest("s", "t", value)


def test_disjoint_original_grids():
    values = [(v, int(v == 630)) for v in CLOCK]
    a = audit.project("s", "d", values)
    b = audit.paired("s", "d", [(v, float(n), 0) for v, n in values[1:]])
    assert a["shares"] == b["shares"] == audit.pin(["s", "d", 1])
    assert a["source"] != b["source"] and a["pause"] is None and b["pause"] == 0
    with pytest.raises(DataQualityError):
        audit.project("s", "d", values[:-1])
    with pytest.raises(DataQualityError):
        audit.paired("s", "d", [(v, 1.5, 0) for v, n in values[1:]])
