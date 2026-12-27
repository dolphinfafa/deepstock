from decimal import Decimal
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_indicator_controls as capture, report_cn_indicator_controls as checks


DAY = "20180228"
CODE = "600001.SH"
FIELDS = [CODE, DAY, 0.1234, 200, 100, 2000, 1000, 10, 50, 0.2468]
ROW = [DAY, "control", CODE, "peer", 0, 1234, 1000000, 2000000, 1000, 1234, 10000000, 20000000]


def message(items, **kwargs):
    table = dict(fields=capture.NOW, items=items)
    table.update(kwargs)
    return json.dumps(dict(code=0, data=table))


def test_dated_request_fixes_scope_and_the_old_contract():
    req = capture.request(CODE, [DAY])
    assert req.body["fields"].split(",") == capture.NOW
    assert req.body["params"] == dict(ts_code=CODE, start_date=DAY, end_date=DAY)
    assert capture.NOW[:7] == capture.PREVIOUS
    for args in [("", [DAY]), (CODE, []), (CODE, [DAY, DAY]), (CODE, ["20210101"]), (CODE, ["20091231"])]:
        with pytest.raises(DataQualityError):
            capture.request(*args)


def test_decimal_input_and_missing_control_require_explicit_handling():
    read = capture.parse(message([FIELDS]), CODE, [DAY])
    assert read[DAY]["turnover_rate"] == Decimal("0.1234")
    assert capture.parse(message([]), CODE, [DAY]) == {}
    for body in (message([FIELDS, FIELDS]), message([FIELDS[:-1]]), message([[CODE, "20180227", *FIELDS[2:]]]),
                 message([FIELDS], has_more=True), message([FIELDS], fields=capture.PREVIOUS),
                 message([FIELDS[:-1] + [True]]), message([FIELDS[:-1] + [float("nan")]]),
                 message([["000001.SZ", *FIELDS[1:]]]), '{"code": 401}'):
        with pytest.raises(DataQualityError):
            capture.parse(body, CODE, [DAY])


def test_share_definitions_are_separate_and_original_values_locked():
    original = capture.parse(message([FIELDS]), CODE, [DAY])[DAY]
    item = checks.inspect(ROW, original)
    assert item["rate"] and item["free_rate"] and not item["rates_equal"] and not item["shares_equal"]
    assert item["own_total"] and item["own_float"] and item["price_same"] and not item["factor_ten"]
    for bad in (None, dict(original, ts_code="000001.SZ"), dict(original, turnover_rate=0.1235),
                dict(original, free_share=None), dict(original, close=Decimal("10.0000001"))):
        with pytest.raises(DataQualityError):
            checks.inspect(ROW, bad)


def test_finer_price_does_not_force_agreement_with_the_daily_bar():
    item = dict(zip(capture.NOW, FIELDS, strict=True))
    row = ROW.copy()
    row[4] = checks.TOTAL | checks.FLOAT
    row[-2:] = [10004000, 20008000]
    updated = dict(item, circ_mv=1000.4, total_mv=2000.8, close=10.004)
    result = checks.inspect(row, updated)
    assert result["explained_by_close"] and result["within_fen"] and not result["price_same"]
    row[8] -= 1
    result = checks.inspect(row, updated)
    assert result["explained_by_close"] and result["different_price"] and not result["within_fen"]
    assert checks.rate_match(1, 0, 2000000) and not checks.rate_match(1, 0, 1999999)
    assert checks.market_match(1500000, 1, 1) and not checks.market_match(1500001, 1, 1)


def test_tenfold_diagnostic_requires_all_four_products():
    row = ROW.copy()
    row[4] = checks.TOTAL | checks.FLOAT | checks.RATE
    row[6:8] = [10000000, 20000000]
    item = dict(zip(capture.NOW, FIELDS, strict=True), total_share=2000, float_share=1000, free_share=500)
    result = checks.inspect(row, item)
    assert result["both_rates_fail"] and result["factor_ten"] and not result["own_total"]
    assert not checks.inspect(row, dict(item, free_share=499))["factor_ten"]
    assert item["total_share"] == 2000 and row[7] == 20000000
