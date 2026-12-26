"""A daily notice cannot, by itself, establish an executable opening."""
from scripts.report_cn_halt_notices import body, clock


def test_signed_full_interval_and_a_separate_duration():
    label = "\u8bc1\u5238\u4ee3\u7801:000001 \u80a1\u7968\u4ea4\u6613\u5f02\u5e38\u6ce2\u52a8\u516c\u544a\n"
    main = "\u516c\u53f8\u80a1\u7968\u5c06\u4e8e2011\u5e74\u5341\u4e8c\u6708\u4e09\u5341\u65e5\u5f00\u5e02\u8d77\u505c\u724c\u4e00\u5c0f\u65f6\u3002"
    footer = "\n\u67d0\u80a1\u4efd\u6709\u9650\u516c\u53f8\u8463\u4e8b\u4f1a"
    assert clock(main, "20111230") == "undated"
    for sentence, expected in [
        ("2011\u5e7412\u670830\u65e5\u4e0a\u53489:30-10:30\u505c\u724c\u4e00\u5c0f\u65f6\u3002", "both_times"),
        ("2011\u5e7412\u670830\u65e5\u5f00\u5e02\u8d77\u505c\u724c\u4e00\u5c0f\u65f6,10:30\u590d\u724c\u3002", "both_times"),
        ("2011\u5e7412\u670830\u65e5\u4e0a\u5348\u5f00\u76d8\u8d77\u505c\u724c1\u5c0f\u65f6\u3002", "opening_duration"),
        ("2011\u5e7412\u670830\u65e5\u4e0a\u5348\u505c\u724c\u4e00\u5c0f\u65f6\u3002", "duration_only"),
        ("2011\u5e7412\u670830\u65e5\u4e0a\u534810:30\u590d\u724c\u3002", "end_only"),
        ("2011\u5e7412\u670830\u65e59:30\u8d77\u505c\u724c\u3002", "start_only"),
        ("2011\u5e7412\u670830\u65e519:30\u8d77\u505c\u724c\u3002", "other_reference"),
        ("2011\u5e7412\u670830\u65e5\u4e0a\u5348\u4e0d\u5f00\u5e02\uff0c\u4e0d\u505c\u724c\u3002", "other_reference"),
        ("2011\u5e7412\u670830\u65e5\u3002\u5f00\u5e02\u8d77\u505c\u724c\u4e00\u5c0f\u65f6\u3002", "undated"),
    ]:
        verified = body([label, sentence, footer], "000001.SZ", "20111230")
        assert verified["wording"] == expected
        assert verified["dated_hour"] == (expected in ("both_times", "opening_duration"))
        assert not body([label, sentence, footer], "000002.SZ", "20111230")["dated_hour"]
        assert not body([label, sentence], "000001.SZ", "20111230")["dated_hour"]


def test_cross_year_typo_and_unrelated_history_are_not_treated_as_the_same_day():
    typo = "\u516c\u53f8\u80a1\u7968\u4e8e2011\u5e743\u670830\u65e5\u4e0a\u5348\u5f00\u5e02\u8d77\u505c\u724c\u4e00\u5c0f\u65f6\u3002"
    assert clock(typo, "20120330") == "different_day"
    mixed = "2012\u5e741\u67086\u65e59:30-10:30\u505c\u724c1\u5c0f\u65f6,\u4e8e2011\u5e741\u67086\u65e510:30\u590d\u724c\u3002"
    assert clock(mixed, "20120106") == "mixed_dates"
    earlier = "\u516c\u53f8\u80a1\u7968\u4e8e2010\u5e745\u670828\u65e5\u5f00\u5e02\u8d77\u505c\u724c\u3002"
    today = "\u516c\u53f8\u80a1\u7968\u5c06\u4e8e2010\u5e746\u67088\u65e5\u4e0a\u534810:30\u590d\u724c\u3002"
    assert clock(earlier + today, "20100608") == "end_only"


def test_issuer_and_reported_times_are_independent():
    text = "\u8bc1\u5238\u4ee3\u7801:600604 900902 \u80a1\u7968\u6ce2\u52a8\u5f02\u5e38\u516c\u544a \u516c\u53f8\u4e8e2012\u5e742\u67086\u65e5\u5f00\u5e02\u8d77\u505c\u724c1\u5c0f\u65f6\u3002\u67d0\u80a1\u4efd\u6709\u9650\u516c\u53f8\u8463\u4e8b\u4f1a"
    assert body([text], "600604.SH", "20120206")["dated_hour"]
    assert not body([text], "600605.SH", "20120206")["dated_hour"]
    assert not body([text], "600604.SH", "20120207")["dated_hour"]
    assert not body([text.replace("\u6ce2\u52a8\u5f02\u5e38", "\u5176\u4ed6")], "600604.SH", "20120206")["dated_hour"]
    assert not body([""], "600604.SH", "20120206")["dated_hour"]
