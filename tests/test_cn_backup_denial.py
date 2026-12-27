"""The earlier refusal is terminal for this endpoint. No provider access in these tests."""
from hashlib import sha256
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_backup_inventory import QUEUE, requested, stages
from scripts.report_cn_backup_denial import validate


def test_both_sides_of_a_pair_have_the_same_eligibility_boundary():
    days = ["20170630", "20170703"]
    pairs = [[day, "rate", "600001.SH", "600002.SH"] for day in days]
    rows = [dict(day=day, label="rate", group=role, code=symbol)
            for day in days for role, symbol in (("case", "600001.SH"), ("peer", "600002.SH"))]
    assert stages(pairs, days, rows) == ([0], [1])
    assert [r.body["params"]["trade_date"] for r in requested(pairs, [1])] == [days[1]] * 2
    with pytest.raises(DataQualityError):
        requested(pairs, [0])
    with pytest.raises(DataQualityError):
        requested(pairs, [1, 1])
    with pytest.raises(DataQualityError):
        stages(pairs, days, rows[::-1])


def test_reject_permission_guess_success_and_different_key():
    clock = "2026-12-27T21:47:11+00:00"
    opening = dict(key="example", started=clock, queue=QUEUE)
    stop = dict(key="example", time=clock, reason="DataQualityError", code=40203, http=200)
    def call(data=None, msg="\u60a8\u6ca1\u6709\u6743\u9650", code=40203, key="example"):
        raw = json.dumps(dict(data=data, msg=msg, code=code)).encode()
        receipt = dict(key=key, http=200, observed=clock, digest=sha256(raw).hexdigest())
        validate("example", opening, receipt, stop, raw)
    call()
    for case in ({"code": 0}, {"msg": "rate limited"}, {"data": []}, {"key": "other"}):
        with pytest.raises(DataQualityError):
            call(**case)
