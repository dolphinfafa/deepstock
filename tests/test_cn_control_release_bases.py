"""Alternative opening amounts remain conditional when they differ from the fiscal opening."""
import pytest

from deepstock.data.store import DataQualityError

from scripts.cn_control_release_bases import issuer, transfer


def shares(n):
    return dict(issued=100, open=n, limited=100-n)


def test_observed_and_implied_restrictions():
    release = ([shares(20), shares(50)], 30)
    result = issuer("002357", release, [shares(30), shares(70)], [shares(30), shares(60)])
    assert result["conditional"] and result["before"] == ["issued"]
    assert result["same"] == result["december"] == ["issued"]
    assert set(result["june"]) == {"issued", "open", "limited"}
    assert transfer(shares(70), 30) == shares(100)


def test_infeasible_cannot_create_negative_balance():
    release = ([shares(20), shares(80)], 60)
    r = issuer("002357", release, [shares(60), shares(70)], [shares(60), shares(60)])
    assert not r["feasible"] and "markers" not in r


@pytest.mark.parametrize("n", [False, 0, -1, 5.0, None])
def test_transfer_requires_positive_integer(n):
    with pytest.raises(DataQualityError):
        transfer(shares(10), n)


def test_different_opening():
    with pytest.raises(DataQualityError):
        issuer("002358", ([shares(20), shares(80)], 60), [shares(20), shares(30)], [shares(40), shares(50)])
