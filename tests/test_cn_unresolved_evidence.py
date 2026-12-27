"""Adjacent source days and printed units retain their separate evidentiary limits."""
from datetime import datetime
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_unresolved_evidence as audit
from scripts.report_cn_previous_covers import cover


def test_cover_month_only():
    title = "Sample 2019 Report "
    assert cover(title + "2020\u5e7404\u6708", "Sample", "2019", "04") == "202004"
    for s in ("2020\u5e7403\u6708", "2020\u5e7404\u670830\u65e5 2020\u5e7404\u6708"):
        with pytest.raises(DataQualityError):
            cover(title+s, "Sample", "2019", "04")


def test_local_day_is_checked_and_never_promoted():
    k = "finalpage/2020-04-30/0123.PDF"
    millis = int(datetime(2020, 4, 30, 23, 1, 2, tzinfo=audit.CHINA).timestamp()) * 1000 + 301
    receipt = {"entries": {k: [["a", k, "title", millis, 300, "id"], "cancelled"]}}
    t = dict(issuer="a", series=[k], exact=[], evidence=[], before=1, publication="20200501", amount="token")
    docs = {k: dict(current="token")}
    covers = {k: dict(day=None)}
    r = audit.earlier(t, covers, docs, receipt, "20200529")
    assert r["timing"][0]["timestamp"] == "2020-04-30T23:01:02.301000+08:00"
    assert not r["same_day"] and r["supplied"] == "20200501"
    for bad in (dict(publication="20200502"), dict(before=2), dict(exact=[k])):
        with pytest.raises(DataQualityError):
            audit.earlier(dict(t, **bad), covers, docs, receipt, "20200529")
    with pytest.raises(DataQualityError):
        audit.earlier(t, covers, docs, receipt, "20200501")
    with pytest.raises(DataQualityError):
        audit.earlier(t, {k: dict(day="20200501")}, docs, receipt, "20200529")
    receipt["entries"][k][0][3] += 3600000
    with pytest.raises(DataQualityError, match="date"):
        audit.trace(k, receipt, "a")


def test_statement_summary_and_cent_precision_are_separate():
    t = dict(issuer="a", period="20120630", publication="20120810", amount="n", exact=["k"])
    x = dict(match="display_different", supplemental="none")
    table = dict(shown="n", summary="s", day=t["publication"], period=t["period"], step=100000, unit=1000000)
    data = ({"k": dict(displayed="s")}, {}, {}, {"k": table}, {}, {}, {})
    result = audit.examine(t, x, {}, data)
    assert result["statement_equal"] and not result["summary_equal"] and not result["exact_cents"]
    table["shown"] = "other"
    with pytest.raises(DataQualityError):
        audit.examine(t, x, {}, data)
    assert audit.examine(t, dict(match="same"), {}, data) is None
