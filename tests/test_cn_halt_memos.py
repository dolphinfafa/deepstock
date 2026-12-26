"""Use a stated interval only on its own date and preserve conflicting evidence."""
from scripts.report_cn_halt_memos import classify


def test_opening_hour_needs_both_endpoints_and_the_right_date():
    d = "20120627"
    row = "\u520a\u767b\u80a1\u7968\u4ea4\u6613\u5f02\u5e38\u6ce2\u52a8\u516c\u544a\uff0c2012-06-27 9:30-10:30\uff0c\u505c\u724c\u4e00\u5c0f\u65f6"
    a = classify([row, row], d)
    assert a["label"] == "first_hour" and a["rows"] == 2 and a["distinct"] == 1
    assert classify(["6\u670827\u65e5\u4e0a\u53489:30-10:30\u505c\u724c\u4e00\u5c0f\u65f6"], d)["label"] == "first_hour"
    assert classify([row], "20120628")["label"] == "ambiguous"
    assert classify(["2011\u5e746\u670827\u65e5\u4e0a\u53489:30-10:30\u505c\u724c\u4e00\u5c0f\u65f6"], d)["label"] == "ambiguous"
    assert classify(["\u80a1\u4ef7\u5f02\u52a8\u516c\u544a\uff0c\u505c\u724c\u4e00\u5c0f\u65f6"], d)["label"] == "duration"
    assert classify(["\u76d8\u4e2d\u4e34\u65f6\u505c\u724c(\u8f83\u5f00\u76d8\u4ef7\u4e0a\u6da8)"], d)["label"] == "intraday"
    assert classify(["13\uff1a00\u8d77\u4e34\u65f6\u505c\u724c\uff0c\u76d8\u4e2d\u505c\u724c"], d)["label"] == "1300"
    assert classify(["\u5f00\u5e02\u8d77\u4e34\u65f6\u505c\u724c\uff0c\u505c\u724c\u534a\u5929"], d)["label"] == "from_open"


def test_a_separate_meeting_date_cannot_establish_a_daylong_halt():
    d = "20100609"
    meeting = "\u53ec\u5f00\u80a1\u4e1c\u5927\u4f1a\uff0c\u505c\u724c\u4e00\u5929\uff0c2010-06-29"
    a = classify([meeting, "\u4ea4\u6613\u5f02\u5e38\u6ce2\u52a8\uff0c\u505c\u724c\u4e00\u5c0f\u65f6"], d)
    assert a["label"] == "duration" and "different_meeting_date" in a["flags"]
    assert classify(["\u505c\u724c\u4e00\u5c0f\u65f6", "\u505c\u724c\u4e00\u5929"], d)["label"] == "ambiguous"
    assert classify(["\u505c\u724c\u8d77\u59cb\u65e5\uff1a2010-06-09\uff0c\u6062\u590d\u4ea4\u6613\u65e5\uff1a2010-06-08\uff0c\u505c\u724c\u4e00\u5c0f\u65f6"], d)["label"] == "ambiguous"
    assert classify([], d)["label"] == "no_halt_row"
