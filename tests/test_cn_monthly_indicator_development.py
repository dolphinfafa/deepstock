from collections import Counter

import numpy as np
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_monthly_indicator_development import (
    DAILY, PREVIOUS, check_totals, summary, untouched, verify_clock,
)


def test_unchanged_dates_have_no_hidden_application():
    syms = ["002563.SZ", "002862.SZ", "603882.SH"]
    verify_clock(syms, "20140704", [])
    verify_clock(syms, "20140416", [(syms[0], "restriction")])
    verify_clock(syms, "20200819", [(syms[1], "reclassification")])
    for d, targets in [("20200918", [(syms[2], "exercise")]), ("20200922", []),
                       ("20200819", [(syms[1], "distribution")])]:
        with pytest.raises(DataQualityError):
            verify_clock(syms, d, targets)


@pytest.mark.parametrize("key", tuple(PREVIOUS))
def test_no_fungible_coverage_or_extra_changes(key):
    old, revised = Counter(PREVIOUS), Counter(PREVIOUS)
    revised["invalid_basic"] = 0
    changes = Counter(total_mcap=15, float_mcap=233, turnover=15)
    check_totals(old, revised, changes)
    with pytest.raises(DataQualityError):
        check_totals(old, revised, changes+Counter(open=1))
    revised[key] += 1
    with pytest.raises(DataQualityError):
        check_totals(old, revised, changes)
    old[key] += 1
    with pytest.raises(DataQualityError):
        check_totals(old, revised, changes)


def test_empty_and_halted_stay_separate():
    inputs = {k: [] for k in DAILY}
    day, names = "20170103", ["600003.SH", "000033.SZ"]
    inputs["suspend_d"] = [dict(ts_code=names[1], trade_date=day, suspend_type="S")]
    actual = untouched(day, inputs, names, np.ones(2, dtype=bool))
    assert actual["confirmed_halt"] == actual["unexplained_absence"] == 1
    with pytest.raises(DataQualityError):
        summary([dict(day=day, old=actual, new=actual, fields=[], role="outside")])
