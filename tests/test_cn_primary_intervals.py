"""Keep category coverage, publication chronology and competing report versions distinct."""
from datetime import datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_primary_intervals import options, permitted, title


def filing(label, number, stamp="2014-08-29", org="o"):
    when = datetime.fromisoformat(stamp).replace(tzinfo=timezone(timedelta(hours=8)))
    return ["000123", f"finalpage/{stamp}/{number}.PDF", label, int(when.timestamp()*1000), 100, org]


SUBJECT = dict(code="000123", period="20140930", day="20141027", organization="o")
ANNUAL = [filing("2014 \u5e74\u534a\u5e74\u5ea6\u62a5\u544a", 1), filing("2014\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u6458\u8981", 2)]
Q = [filing("2014\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u6b63\u6587", 3, "2014-04-27"), filing("2014\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u5168\u6587", 4, "2014-04-27")]


def test_quarter_body_separate_from_summary_and_directory_gap():
    assert title("2014\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u6b63\u6587") == ("20140930", "body", True)
    assert title("2014\u5e74\u5e74\u5ea6\u62a5\u544a\u6458\u8981") == ("20141231", "summary", True)
    assert not title("2014\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u6458\u8981")[-1]
    assert not title("2014\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u6b63\u6587\uff08\u5df2\u53d6\u6d88\uff09")[-1]
    with pytest.raises(ValueError):
        title("2014\u5e74\u5e74\u5ea6\u4e1a\u7ee9\u9884\u544a")
    rows = options(SUBJECT, ANNUAL + Q, False, True)
    assert permitted(rows["20140630"]) and not permitted(rows["20140331"])
    assert permitted(options(SUBJECT, Q, True, True)["20140331"])


def test_conflicts_veto_the_period_and_dates_are_strict():
    assert not permitted(options(SUBJECT, ANNUAL[:1], True, True)["20140630"])
    other = filing("2014\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\uff08\u5df2\u53d6\u6d88\uff09", 6)
    check = options(SUBJECT, ANNUAL + [other], True, True)["20140630"]
    assert check["tied"] and check["marked"] and not permitted(check)
    following = [filing("2014\u5e74\u534a\u5e74\u5ea6\u62a5\u544a", 1, "2014-10-27"), filing("2014\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", 2, "2014-10-25"),
                 filing("2014\u5e74\u5e74\u5ea6\u62a5\u544a", 3), filing("2012\u5e74\u534a\u5e74\u5ea6\u62a5\u544a", 4, "2012-08-26")]
    assert options(SUBJECT, following, True, True) == {}
    with pytest.raises(DataQualityError):
        options(SUBJECT, [filing("2014\u5e74\u534a\u5e74\u5ea6\u62a5\u544a", 6, org="p")], True, True)
