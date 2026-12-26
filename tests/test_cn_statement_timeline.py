"""Independent database replay with disclosure-day ties, warnings and changing periods."""
from contextlib import closing
import sqlite3

import pytest

from deepstock.data.store import DataQualityError
from scripts import audit_cn_statement_timeline as audit


def case(rows, cutoffs=("20160429",)):
    db = sqlite3.connect(":memory:")
    db.executescript(audit.SCHEMA)
    db.executemany("INSERT INTO stream VALUES (?,?,?,?,?,?)", [
        ("issuer", source, period, stamp, audit.amount_token(value), warning) for
        source, period, stamp, value, warning in rows])
    db.executemany("INSERT INTO months VALUES ('issuer',?)", [(d,) for d in cutoffs])
    db.executescript(audit.BUILD)
    return db


BASE = [("1", "20160331", "20160421", 4, 0), ("1", "20150331", "20150425", 2, 0)]
ORIGINAL = [("5", "20151231", "20160422", -11.02, 0), ("first", "20151231", "20160422", -11.02, 0),
            ("copy", "20151231", "20160422", -11.02, 0)]


def test_sql_eligibility_original_date_and_no_earlier_missing_period():
    with closing(case(BASE + ORIGINAL, ["20160422", "20160423"])) as db:
        months, counts = audit.statistics(db)
        assert months["original_incomplete"] == 2 and months["joint_complete"] == 1
        assert counts["screened"] == counts["earliest"] == counts["incomplete_after"] == 1


def test_equal_later_document_is_not_an_exact_match():
    with closing(case(BASE + ORIGINAL + [("copy", "20151231", "20160426", -11.02, 0)])) as db:
        _, counts = audit.statistics(db)
        assert counts["same_value_later_copy"] == 1 and counts["earliest"] == 1 and not counts["screened"]


@pytest.mark.parametrize("extra", [
    ("4", "20150331", "20160421", 3, 0),
    ("copy", "20151231", "20160422", -11.02, 0),
    ("5", "20151231", "20160422", 11.02, 0),
    ("copy", "20151231", "20160423", -11.02, 1),
])
def test_later_comparison_duplicate_document_and_ambiguous_ties_are_not_silent_fills(extra):
    with closing(case(BASE + ORIGINAL + [extra])) as db:
        _, counts = audit.statistics(db)
        assert counts["screened"] == 0


def test_quarantined_fractional_comparative_survives_grouping_and_blocks_the_screen():
    fine = dict(ts_code="issuer", report_type="4", end_date="20150331", f_ann_date="20160421",
                n_income_attr_p=2.001)
    raw = list(audit.load_rows("issuer", "4", [fine]))
    assert raw[0][4] == "!"
    db = sqlite3.connect(":memory:")
    with closing(db):
        db.executescript(audit.SCHEMA)
        rows = [("issuer", k, p, d, audit.amount_token(v), w)
                for k, p, d, v, w in BASE + ORIGINAL + [("4", "20150331", "20160421", 2, 0)]]
        db.executemany("INSERT INTO stream VALUES (?,?,?,?,?,?)", rows + raw)
        db.execute("INSERT INTO months VALUES ('issuer','20160429')")
        db.executescript(audit.BUILD)
        _, checks = audit.statistics(db)
        assert checks["screened"] == 0 and checks["different_comparison"] == 1
    with pytest.raises(DataQualityError):
        list(audit.load_rows("issuer", "5", [dict(fine, report_type="5")]))


def test_new_current_period_can_create_a_fresh_missing_component():
    rows = [("1", "20151231", "20160422", 22, 0), ("5", "20160331", "20160425", 9, 0)]
    with closing(case(rows)) as db:
        totals, _ = audit.statistics(db)
        assert totals["complete_new_period"] == totals["complete_to_missing"] == 1
        assert totals["joint_complete"] == 0


def test_supplemental_fingerprint_is_private_and_cannot_publish_a_strategy_input(tmp_path):
    with closing(case(BASE + ORIGINAL)) as db:
        register = audit.register(db)
    assert len(register["records"]) == 1
    assert "11.02" not in str(register)
    packet = dict(register, strategy_input_approved=False)
    key = audit.persist(tmp_path, packet)
    assert key == audit.persist(tmp_path, packet)
    with pytest.raises(DataQualityError):
        audit.persist(tmp_path, dict(packet, strategy_input_approved=True))
    with pytest.raises(DataQualityError):
        audit.amount_token(0.123)
