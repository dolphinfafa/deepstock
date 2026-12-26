"""Do not convert a following day's announcement or a duration into an opening decision."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_halt_cases import bulletin, reading


def test_bulletin_needs_a_historical_identity_and_reports_only_duration():
    t = "\u80a1\u6d77\u5bfc\u822a8\u670829\u65e5 2011-08-29 000587 *ST\u5149\u660e *ST\u5149\u660e\u505c\u724c\u4e00\u5c0f\u65f6\u3002"
    assert bulletin(t) == "duration_only"
    for missing in ("000587", "2011-08-29", "\u4e00\u5c0f\u65f6"):
        with pytest.raises(DataQualityError):
            bulletin(t.replace(missing, ""))


def test_a_later_publication_stays_later():
    entry = ["600615", "finalpage/2011-07-05/59634718.PDF"]
    doc = ["600615 text 2011\u5e747\u67084\u65e513:00\u8d77\u505c\u724c \u80a1\u4efd\u6709\u9650\u516c\u53f8"]
    result = reading(entry, doc)
    assert result["publication"] > result["day"] and result["statement"] == "afternoon_start"
    with pytest.raises(DataQualityError):
        reading([entry[0], entry[1].replace("07-05", "07-04")], doc)
    with pytest.raises(DataQualityError):
        reading(entry, ["", *doc])


def test_prior_stop_does_not_explain_a_later_open():
    entry = ["000587", "finalpage/2011-08-29/59883904.PDF"]
    doc = "000587 text 2011\u5e748\u670824\u65e59:30\u5206\u8d77\u505c\u724c \u80a1\u4efd\u6709\u9650\u516c\u53f8"
    assert reading(entry, [doc])["statement"] == "prior_day_only"
    with pytest.raises(DataQualityError):
        reading(entry, [doc, "\u590d\u724c"])
