import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_monthly_minute_clocks as audit


TEXT = ("\u4e0a\u6d77\u8bc1\u5238\u4ea4\u6613\u6240\u4ea4\u6613\u89c4\u5219,\u81ea2012\u5e7407\u670803\u65e509\u65f646\u5206\u5f00\u59cb\u6682\u505cNST\u535a\u901a(600455)\u4ea4\u6613,"
        "\u81ea2012\u5e7407\u670803\u65e510\u65f616\u5206\u8d77\u6062\u590d\u4ea4\u6613\u3002\u672c\u6240\u53ef\u5b9e\u65bd\u7b2c\u4e8c\u6b21\u505c\u724c\u3002\u4e0a\u6d77\u8bc1\u5238\u4ea4\u6613\u62402012\u5e7407\u670803\u65e5")


def test_announcement_dates_and_secondary_warning():
    result = audit.announcement(TEXT)
    assert (result["first"], result["last"]) == ("09:46:00", "10:16:00")
    assert result["exchange"] and result["conditional"]
    assert not audit.announcement(TEXT[:-1])["exchange"]


@pytest.mark.parametrize("before,after", [("600455", "600456"), ("2012", "2021"), ("07\u6708", "06\u6708"),
                                         ("09\u65f646\u5206", "10\u65f616\u5206"), ("10\u65f616\u5206", "15\u65f600\u5206"),
                                         ("\u4e0a\u6d77\u8bc1\u5238\u4ea4\u6613\u6240\u4ea4\u6613\u89c4\u5219", "")])
def test_wrong_code_period_and_rule(before, after):
    with pytest.raises(DataQualityError):
        audit.announcement(TEXT.replace(before, after))


def test_mixed_multiple_notices_are_rejected():
    with pytest.raises(DataQualityError):
        audit.announcement(TEXT+TEXT)


def test_calendar_remains_distinct_from_secondary_time():
    old = dict(verified=True, main=True, robust=True, focus=False, intervals=[dict(start=34560, end=36960)])
    updated = audit.sensitivity(old, list(range(577, 588)), audit.announcement(TEXT))
    assert updated["literal"] and not updated["robust"]
    assert updated["intervals"][0]["interior"] == [587*60] and old["intervals"][0]["start"] == 34560
    with pytest.raises(DataQualityError):
        audit.sensitivity(dict(old, main=False), [587], audit.announcement(TEXT))


def test_no_unregistered_page(tmp_path):
    with pytest.raises(DataQualityError):
        audit.entry(tmp_path, audit.JOB[:-1]+["elsewhere"])
    with pytest.raises(DataQualityError):
        audit.capture(tmp_path, approval=None)
