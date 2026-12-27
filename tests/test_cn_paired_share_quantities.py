"""Use the actual integer volumes on each side of the closing auction."""
from decimal import Decimal

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_paired_share_quantities import check, examine, fit, published, tally


@pytest.mark.parametrize("q,decision", [(10000, "in"), (9999, "edge"), (10001, "edge"), (10002, "out")])
def test_precise_half_step(q, decision):
    assert fit(q, 2000000, 5000, 4, 4) == fit(q, 2000000, 500000, 6, 4) == decision


def test_no_rerounding_of_second_center():
    assert fit(10, 1000, 1000051, 6, 4) == "out"
    assert fit(10, 1000, 1000049, 6, 6) == "out"
    assert fit(10, 1000, 1000049, 6, 4) == "in"
    with pytest.raises(DataQualityError):
        examine(10, 1, 3, 5, 1000, 990, 300)
    with pytest.raises(DataQualityError):
        fit(True, 10, 0, 6, 4)


def test_prior_period_no_auction():
    item = dict(trade_date="20130715", ts_code="002357.SZ", turnover_rate_f="2", free_share="0.05")
    row = ["20130715", "rate", "002357.SZ", "case", 0, 10, 1000, 2000, 3, 10000]
    alt = ["3", "10", "0.500000"]
    result = check(row, alt, item, None, None)
    assert tally([result], "secondary", "remainder") == {"absent": 1}
    answer = tally([result], "secondary", "total")
    assert answer["floating_both"] == answer["issued_fine"] == 1 and answer["issued_first"] == 0


def test_closing_quantity_does_not_apply_to_earlier_pair():
    item = dict(trade_date="20201023", ts_code="601126.SH", turnover_rate_f="2", free_share="0.05")
    row = ["20201023", "rate", "601126.SH", "case", 0, 12, 1000, 2000, 3, 10000]
    other = ["3", "12", "0.600000"]
    prior = dict(total=dict(primary=False, free=False), remainder=dict(primary=True, free=True))
    controls = dict(day=row[0], code=row[2], side="case", different=False, primary=prior, secondary=prior)
    auction = dict(vol=Decimal(2), ts_code=row[2], trade_date=row[0])
    actual = check(row, other, item, auction, controls)
    assert tally([actual], "secondary", "remainder")["floating_both"] == 1
    for changed in (None, dict(auction, vol=1), dict(auction, trade_date="20130715")):
        with pytest.raises(DataQualityError):
            check(row, other, item, changed, controls)


def test_mapping_requires_exact_class_equality():
    table = dict(issuer="601126", target="20201023", complete=True,
                 checks={"closing": {"target_checks": {"open": {"equal": ["issued"]}}}})
    with pytest.raises(DataQualityError):
        published({"records": {"1207408953": table}})
