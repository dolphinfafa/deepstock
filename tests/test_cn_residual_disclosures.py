"""All chronological checks operate on signed fen without emitting financial tables."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_residual_disclosures as check


def test_signed_fen_and_fiscal_year_alignment():
    parts = dict(current=("20160930", "20161028", 501), annual=("20151231", "20160422", -999),
                 interim=("20150930", "20151031", -750))
    assert check.arithmetic("20160930", "20161031", parts) == check.amount(252)
    assert check.arithmetic("20151231", "20160430", {"current": parts["annual"]}) == check.amount(-999)
    for bad in [dict(parts, interim=("20150930", "20161031", 500)),
                dict(parts, interim=("20150630", "20151031", 400)),
                dict(parts, current=("20160930", "20161022", 1.0)),
                {"current": parts["current"]}]:
        with pytest.raises(DataQualityError):
            check.arithmetic("20160930", "20161031", bad)


def study_row(role, period, stamp, fen, **kwargs):
    data = dict(c="000001.SZ", cut="20200630", tier="missing", role=role, p=period, stamp=stamp,
                token=check.amount(fen) if stamp else None, publication=None, public_value=None, warned=None,
                later_date=None, later_value=None, missing=1, conflict=0, earliest=None, old_gap=1, base_stamp=stamp)
    data.update(kwargs)
    return data


def test_new_current_period_cannot_hide_a_late_annual():
    rows = [study_row("annual", "20191231", None, 0),
            study_row("current", "20200331", "20200429", 200),
            study_row("interim", "20190331", "20190429", 100)]
    numbers = {(d["c"], d["p"], d["stamp"], d["token"]): v for d, v in zip(rows[1:], [200, 100], strict=True)}
    for day, kind in [("20200630", "same_day"), ("20200701", "later")]:
        data = check.diagnosis(rows, numbers, {}, {"000001.SZ": day}, {})
        assert data["trailing_sha256"] is None and data["category"] == kind
    with pytest.raises(DataQualityError):
        check.diagnosis(rows, numbers, {}, {"000001.SZ": "20200629"}, {})


def test_newly_located_term_does_not_clear_conflicts_in_other_terms():
    annual = study_row("annual", "20191231", None, 0, publication="20200428",
                       public_value=check.amount(300), warned=0)
    now = study_row("current", "20200331", "20200429", 200)
    past = study_row("interim", "20190331", "20190429", 100,
                     later_date="20200429", later_value=check.amount(123))
    from_archive = {(d["c"], d["p"], d["stamp"], d["token"]): v
                    for d, v in zip([now, past], [200, 100], strict=True)}
    located = {("000001.SZ", "20191231"): ("20200428", 300)}
    result = check.diagnosis([annual, now, past], from_archive, located, {}, {})
    assert result["category"] == "prior_original" and result["trailing_sha256"] == check.amount(400)
    assert result["warnings"] == ["later_comparative"]
    with pytest.raises(DataQualityError):
        check.diagnosis([annual, now, past], from_archive, {("000001.SZ", "20191231"): ("20200428", 299)}, {}, {})


def test_exact_addition_requires_the_last_publication_of_the_same_amount():
    row = study_row("current", "20191231", "20200428", 100, missing=0, tier="strict",
                    public_value=check.amount(100), warned=0, publication="20200428", base_stamp=None)
    numbers = {(row["c"], row["p"], row["stamp"], row["token"]): 100}
    assert not check.diagnosis([row], numbers, {}, {}, {})["warnings"]
    for bad in [dict(row, publication="20200430"), dict(row, warned=1), dict(row, public_value=check.amount(-100))]:
        with pytest.raises(DataQualityError):
            check.diagnosis([bad], numbers, {}, {}, {})
