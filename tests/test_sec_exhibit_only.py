from datetime import date, timedelta

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_exhibit_only as view


NOW = date(2024, 6, 30)
BEFORE = date(2023, 6, 30)
ACCEPTED = date(2024, 7, 10)


def pair(d, col, **extra):
    return [dict(dict(version="main", row=i, table=1, column=[col, col + 1], kind=k,
                      label_sha=k, end=d.isoformat(), form="10-Q", signed=str(i * 10)), **extra)
            for i, k in enumerate(view.KINDS)]


def fixture():
    return pair(NOW, 1) + pair(BEFORE, 2)


@pytest.fixture
def classify(monkeypatch):
    monkeypatch.setattr(view, "verify", lambda *_: ["verified", "verified"])
    return lambda cells: view.horizon(cells, {"main": "raw"}, "10-Q", ACCEPTED)


def test_selection_does_not_need_an_input_value_or_file_order(classify):
    group = fixture()
    result = classify(group)
    assert classify(group[::-1]) == result
    assert result["paired"] and result["strict"] and result["lag_days"] == 10
    assert all("signed" not in r and r["amount"] for r in result["main"] + result["prior"])
    changed = [dict(c, signed="-1.05") for c in group]
    revised = classify(changed)
    assert revised["paired"] and revised["main"] != result["main"]
    assert classify(group + pair(NOW, 3, form="10-K")) == result


def test_competing_cells_and_duplicates(classify):
    original = fixture()
    added = dict(original[0], version="extra")
    assert classify(original + [added])["current"] == "repeated"
    assert classify(original + [dict(added, signed="0.01")])["current"] == "conflict"
    assert classify(original + [original[3]])["earlier"] == "repeated"
    different = [dict(original[0], version="extra"), *original[1:]]
    assert classify(different)["current"] == "multiple_documents"
    assert view.token("-0") == view.token("0.000") and view.token("0.01") != view.token("-0.01")
    with pytest.raises(DataQualityError):
        view.token("NaN")


def test_latest_end_cannot_fall_back(classify):
    assert classify([])["current"] == "absent"
    assert classify(fixture() + pair(ACCEPTED, 3))["current"] == "future_or_equal"
    assert classify(fixture() + pair(ACCEPTED + timedelta(days=1), 3))["current"] == "future_or_equal"
    assert classify(fixture() + pair(NOW + timedelta(days=1), 3)[:1])["current"] == "incomplete"
    assert classify(fixture()[:2])["earlier"] == "no_date"
    assert classify(fixture() + pair(BEFORE - timedelta(days=1), 3))["earlier"] == "multiple_dates"


@pytest.mark.parametrize("delta,valid", [(349, False), (350, True), (380, True), (381, False)])
def test_year_separation_is_inclusive(classify, delta, valid):
    prior = pair(NOW - timedelta(days=delta), 2)
    assert classify(fixture()[:2] + prior)["paired"] == valid


def test_prior_observation_requires_matching_rows_and_separate_columns(classify):
    for mutation in ({"version": "extra"}, {"label_sha": "other"}, {"table": 2}):
        assert classify(fixture()[:2] + pair(BEFORE, 2, **mutation))["earlier"] == "different_rows"
    assert classify(fixture()[:2] + pair(BEFORE, 1))["earlier"] == "overlap"
    assert classify(fixture()[:2] + pair(BEFORE, 2, row=1))["earlier"] == "positions"


def test_both_periods_need_a_common_independent_reading(classify, monkeypatch):
    for first, second, expected in (
        (["markup", "verified"], ["markup", "verified"], True),
        (["verified", "markup"], ["markup", "verified"], False),
        (["verified", "verified"], ["markup", "markup"], False),
    ):
        outputs = iter([first, second])
        monkeypatch.setattr(view, "verify", lambda *_: next(outputs))
        assert classify(fixture())["paired"] == expected
