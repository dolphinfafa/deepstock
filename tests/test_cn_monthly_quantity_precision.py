import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_monthly_quantity_precision as study


def reading(value):
    return dict(study.display("s", "d", value), bucket=study.bucket("s", "d", value))


def test_fixed_policy_and_exact_units():
    study.policy()
    item = study.compare("s", "d", 9975, reading(10000))
    assert item["nearest"] and not item["floor"] and item["limited"]
    assert item["range"] == [1, 98] and not item["equal"] and not item["bucket"]


@pytest.mark.parametrize("a,b,exact,nearest,floor,bucket,limited", [
    (9999, 9999, True, True, True, True, False),
    (10020, 10060, False, False, True, True, False),
    (10056, 10060, False, True, True, True, True),
    (9950, 10000, False, True, False, False, False),
    (10000, 19999, False, False, False, True, False),
    (9950, 20100, False, False, False, False, False),
])
def test_evidence_categories_are_separate(a, b, exact, nearest, floor, bucket, limited):
    x = study.compare("s", "d", a, reading(b))
    assert [x[v] for v in ("equal", "nearest", "floor", "bucket", "limited")] == [
        exact, nearest, floor, bucket, limited]


def test_no_inconsistent_bucket():
    with pytest.raises(DataQualityError):
        study.compare("s", "d", 9999, dict(reading(9991), bucket="wrong"))
    with pytest.raises(DataQualityError):
        study.compare("s", "d", 9980, dict(reading(9980), nearest="wrong"))
    assert study.profile([dict(primary=None)])["seen"] == 0
