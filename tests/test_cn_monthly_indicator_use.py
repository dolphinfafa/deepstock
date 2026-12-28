import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_monthly_indicator_use import applications, counts, uses


def test_only_direct_capitalization_inputs():
    fields = ["float_mcap", "total_mcap", "turnover"]
    assert all(uses(0, fields).values())
    assert uses(19, fields) == dict(long_turnover=True, short_turnover=True, current_float=False, current_total=False)
    assert uses(20, fields) == uses(249, fields) == dict(long_turnover=True, short_turnover=False,
                                                          current_float=False, current_total=False)
    assert not any(uses(3, ["float_mcap"]).values())
    with pytest.raises(DataQualityError):
        uses(0, ["open"])


@pytest.mark.parametrize("age", [-1, 250, True, 1.5])
def test_closed_window(age):
    with pytest.raises(DataQualityError):
        uses(age, [])


def test_calendar_independent_of_original_register():
    a, b, c, d = "20140415", "20140430", "20150501", "20150504"
    cutoffs = [(10, b), (249, c), (250, d)]
    row = dict(day=a, direct=False, earliest_use=b, links=[dict(age=10, cutoff=b), dict(age=249, cutoff=c)])
    assert applications(row, {a: 0}, cutoffs) == {b: 10, c: 249}
    for change in [dict(direct=True), dict(earliest_use=c), dict(links=row["links"][:1]),
                   dict(links=row["links"]*2), dict(links=[dict(age=10, cutoff=b), dict(age=248, cutoff=c)])]:
        with pytest.raises(DataQualityError):
            applications(dict(row, **change), {a: 0}, cutoffs)


def test_later_difference_with_no_change_at_month_end():
    links = [dict(age=10, daily=[], later=["float_mcap"], changed=uses(10, ["float_mcap"]), delayed=True)]
    result = counts([dict(symbol="000033.SZ", links=links)])["000033.SZ"]
    assert result["later"] == result["extra_differences"] == 1 and not result["touched"]
