import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_monthly_halt_returns as review


DATES = ["20121205", "20121206", "20121207", "20121210"]
SYMBOL = "000033.SZ"


def history(day, api):
    if api == "daily":
        return [{"ts_code": SYMBOL}] if day in (DATES[0], DATES[-1]) else []
    return [dict(ts_code=SYMBOL, suspend_type="R" if day == DATES[-1] else "S", suspend_timing=None)]


def test_intermediate_suspensions_do_not_include_the_two_quoted_dates():
    data = review.sequence(SYMBOL, DATES[0], DATES[-1], DATES, history)
    assert [r["quoted"] for r in data] == [True, False, False, True]
    assert [r["flag"] for r in data] == ["S", "S", "S", "R"]


@pytest.mark.parametrize("api,d", [("daily", 0), ("daily", 1), ("daily", 3), ("suspend_d", 1), ("suspend_d", 3)])
def test_reject_absent_quote_extra_quote_or_wrong_daily_status(api, d):
    def query(day, which):
        if (day, which) != (DATES[d], api):
            return history(day, which)
        return [] if d != 1 or api != "daily" else history(DATES[0], api)

    with pytest.raises(DataQualityError):
        review.sequence(SYMBOL, DATES[0], DATES[-1], DATES, query)


def test_both_readings_must_keep_the_dated_return():
    text = "002089"+"".join(review.CLAUSES["62924725"][2])
    layers = dict(pdfium=[text], pypdf=[text])
    assert review.checked("62924725", "002089", layers)["category"] == "open_return"
    layers["pypdf"] = [text[:-4]]
    with pytest.raises(DataQualityError):
        review.checked("62924725", "002089", layers)
    with pytest.raises(DataQualityError):
        review.checked("00000000", "002089", layers)


def test_a_possible_date_cannot_replace_a_scheduled_return():
    docs = {n: dict(code="002089", printed=[True, True], day="20130810", category="start_only")
            for n in review.SPANS["002089"][2]}
    with pytest.raises(DataQualityError):
        review.evidence("002089.SZ", "20130806", "20130812", docs)


def test_date_alone_is_not_an_open():
    docs = {n: dict(code="000033", printed=[True, True], day="20121219", category="dated_return")
            for n in review.SPANS["000033"][2]}
    evidence = review.evidence(SYMBOL, DATES[0], "20121219", docs)
    assert not evidence["precise"] and evidence["announced"] == "date"
