import pytest

from deepstock.data.store import DataQualityError


from scripts.report_cn_monthly_warning_roster import API, COLUMNS, Roster, check_stop, confirm


def test_prepared_request_has_only_date_and_warning_fields():
    query = Roster(API, {"trade_date": "20130426"})
    assert query.body == dict(api_name=API, fields=",".join(COLUMNS), params={"trade_date": "20130426"})


@pytest.mark.parametrize("params", [{}, {"ts_code": "600001.SH"}, {"trade_date": "20210101"}])
def test_outside_scope_rejected(params):
    with pytest.raises(DataQualityError):
        _ = Roster(API, params).body


def test_denial_identity_and_response_cannot_be_inferred(tmp_path):
    with pytest.raises(DataQualityError):
        check_stop(tmp_path, Roster(API, {"trade_date": "20130426"}), {})
    with pytest.raises(DataQualityError):
        confirm({"data": []}, {}, {})
