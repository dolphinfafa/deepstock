import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_monthly_priority_checks as audit


def reading(value):
    return audit.display("x", "d", value)


@pytest.mark.parametrize("daily,minute,expected", [
    (151, 151, [0, 0]), (150, 150, [0, 0]), (150, 151, None), (145, 155, None),
    (200, 250, None), (151, 199, [-48, 48]), (249, 200, [-49, 49]),
    (151, 249, [1, 98]), (249, 151, [-98, -1]),
])
def test_bounds_only_on_an_untied_common_rounding(daily, minute, expected):
    assert audit.bounds(reading(daily), reading(minute)) == expected


def test_tight_bounds_over_interior_of_a_lot():
    # Every possible remainder in one untied nearest bin, both directions.
    rows = {n: reading(n) for n in range(151, 250)}
    limits = {}
    for d in rows:
        for m in rows:
            band = tuple(audit.bounds(rows[d], rows[m]))
            limits.setdefault(band, set()).add(m-d)
    assert len(limits) == 5
    assert all((min(v), max(v)) == k for k, v in limits.items())


def test_actual_equality_must_survive_rounding():
    orig = dict(day="d", grid="complete", total=reading(199)["shares"], first=630, last=900)
    record = dict(primary=dict(reading(199), source=audit.pin(orig), first=630, last=900, pause=None),
                  alternate=None, disputed=True, symbol="x", day="d", printed=reading(200)["nearest"])
    earlier = dict(symbol="x", day="d", main=True, grid="different", daily_equal=True, minute_daily=False, second_daily=False)
    result = audit.check(record, earlier, orig, None, 200, 200)
    assert result["daily_primary"] == "both" and result["primary"]["display"] == "nearest"
    assert result["primary"]["difference"] == [-98, -1] and not result["primary"]["exact"]
    assert result["alternate"] is None
    with pytest.raises(DataQualityError):
        audit.check(record, earlier, orig, None, 200, 201)
    with pytest.raises(DataQualityError):
        audit.check(record, earlier, dict(orig, first=631), None, 200, 200)
    with pytest.raises(DataQualityError):
        audit.check(record, dict(earlier, minute_daily=True), orig, None, 200, 200)


def test_empty_selection_never_yields_a_clean_audit():
    with pytest.raises(DataQualityError):
        audit.scope([], [])
