from contextlib import closing
import sqlite3

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_terminal_control as audit
from scripts.report_cn_correction_evidence import amount


def test_terminal_sql_cannot_select_a_comparison_or_advance_the_fiscal_period():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE versions(c TEXT,kind TEXT,p TEXT,d TEXT,token TEXT);
            CREATE TABLE detail(c TEXT,cut TEXT,src TEXT,role TEXT,p TEXT,stamp TEXT,token TEXT);
        """)
        base = ("000001.SZ", "20170531", "joined")
        known = [("current", "20170331", "20170427", 10), ("annual", "20161231", "20170420", 5),
                 ("interim", "20160331", "20160425", 8)]
        db.executemany("INSERT INTO detail VALUES (?,?,?,?,?,?,?)",
                       [(*base, role, p, d, amount(v)) for role, p, d, v in known])
        rows = [(base[0], "joined", p, d, amount(v)) for _, p, d, v in known]
        rows.extend([(base[0], "4", "20161231", "20180201", amount(20)),
                     (base[0], "joined", "20170630", "20170703", amount(30)),
                     (base[0], "joined", "20161231", base[1], amount(-15))])
        db.executemany("INSERT INTO versions VALUES (?,?,?,?,?)", rows[::-1])
        revisions = audit.changes(db, {amount(i): i for i in (5, 8, 10, 20, 30, -15)})
        assert list(revisions) == [base] and len(revisions[base]) == 1
        observed, = db.execute(audit.CHECK)
        assert observed[5:7] == (7, -13)
        assert audit.stats(observed, revisions[base]) == {
            "later_version": 1, "role_annual": 1, "different_terms": 1, "different_total": 1, "opposite": 1}
        with pytest.raises(DataQualityError):
            audit.stats(observed, [])


def test_distinguish_zero_totals_from_conflicts_and_offsetting_differences():
    assert audit.alternative(None, 0, 1, 1) == "would_fill"
    assert audit.alternative(0, None, 1, 1) == "would_lose"
    assert audit.alternative(None, None, 0, 0) == "still_incomplete"
    assert audit.alternative(0, 5, 1, 1) == "different_total"
    assert audit.alternative(0, 0, 1, 0) == "same_amount"
    assert audit.alternative(-1, -1, 2, 2) == "offsetting"
    with pytest.raises(DataQualityError):
        audit.alternative(0, 0, 1, 1)
    with pytest.raises(DataQualityError):
        audit.alternative(1, 2, 0, 0)


def test_same_day_release_is_counted_only_in_the_terminal_control():
    key = ("600001.SH", "20200430", "joined")
    row = [*key, 3, 0, None, 5, 1, 1, 1, 0, 0, key[1], key[1], key[1]]
    terms = [["annual", "20191231", None, None, key[1], amount(8)]]
    stats = audit.stats(row, terms)
    assert stats["would_fill"] and not stats["different_total"]
    row[-1] = "20200429"
    with pytest.raises(DataQualityError):
        audit.stats(row, terms)
    assert "withheld" in audit.labels(row, {key[:2]: dict(status="same_day", history="new_gap")}, set())
    assert "proposed" not in audit.labels(row, {}, set())
