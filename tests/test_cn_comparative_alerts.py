"""Check exact arithmetic, comparison timing and duplicate treatment on artificial data."""
from decimal import Decimal
import gzip
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace

import pytest

from deepstock.data.store import DataQualityError
from scripts import audit_cn_statement_timeline as timeline
from scripts import report_cn_comparative_alerts as alerts


def test_amount_boundaries_and_signs():
    assert alerts.variation(10, 9)["one_fen"] == 1
    assert not alerts.variation(10, 9)["over_ten_percent"]
    assert alerts.variation(-1000, -899)["over_ten_percent"]
    assert alerts.variation(-5000, 5000)["through_100_yuan"]
    assert alerts.variation(-5001, 5000)["above_100_yuan"]
    assert alerts.variation(-5001, 5000)["opposite_sign"]
    assert alerts.variation(0, -1)["to_or_from_zero"]
    assert not alerts.variation(0, -1)["over_ten_percent"]
    for bad in (True, 1, 1.0, Decimal(3)):
        with pytest.raises(DataQualityError):
            alerts.variation(1, bad)


def test_decimal_receipts_preserve_unrounded_sub_fen_and_large_amounts(tmp_path):
    req = SimpleNamespace(key="a", params={"ts_code": "x"}, body={"test": "a"})
    native = tmp_path / "native/income/a.json.gz"
    receipt = tmp_path / "requests/income/a.json"
    for f in (native, receipt):
        f.parent.mkdir(parents=True)
    payload = b'{"data":{"fields":["ts_code","end_date","f_ann_date","report_type","n_income_attr_p"],' \
              b'"items":[["x","20190331","20200424",4,-0.002],["x","20190331","20200424",4,900719925474099.47]]}}'
    native.write_bytes(gzip.compress(payload))
    receipt.write_text(json.dumps(dict(version="1", request=req.body,
                                       response_sha256=alerts.sha256(payload).hexdigest())))
    numbers, fine, counts = {}, [], alerts.Counter()
    alerts.signed(SimpleNamespace(root=Path(tmp_path)), req, "1", "4", numbers, fine, counts)
    assert set(numbers.values()) == {90071992547409947}
    assert counts == {"4": 2} and len(fine) == 1 and fine[0][1] == alerts.sha256(b"-0.002").hexdigest()
    native.write_bytes(gzip.compress(payload + b" "))
    with pytest.raises(DataQualityError):
        alerts.signed(SimpleNamespace(root=tmp_path), req, "1", "4", {}, [], alerts.Counter())


def test_same_day_and_future_comparatives_do_not_enter_a_prior_month():
    db = sqlite3.connect(":memory:")
    try:
        db.executescript(timeline.SCHEMA)
        db.executemany("INSERT INTO months VALUES('c',?)", [("20200430",), ("20200529",), ("20200630",)])
        db.executemany("INSERT INTO stream VALUES('c',?,?,?,?,0)", [
            ("1", "20190331", "20190429", "old"),
            ("1", "20191231", "20200318", "annual"),
            ("1", "20200331", "20200429", "cur"),
            ("4", "20190331", "20200430", "changed"),
            ("4", "20190331", "20200530", "a"),
            ("4", "20190331", "20200530", "b"),
        ])
        db.executescript(timeline.BUILD)
        rows = list(db.execute(alerts.MISMATCH))
        assert [(r[1], r[2], r[7], r[-1]) for r in rows] == [
            ("20200529", "interim", "changed", "previously_available"),
            ("20200630", "interim", "?", "previously_available"),
        ]
    finally:
        db.close()
