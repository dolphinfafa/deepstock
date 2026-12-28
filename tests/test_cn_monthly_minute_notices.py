import pytest

from deepstock.data.store import DataQualityError


from scripts import cn_monthly_minute_notices as audit


SZ = ("N(000820)\u76d8\u4e2d\u6d4b\u8bd5,\u672c\u6240\u81ea\u4eca\u65e509\u65f630\u520603\u79d2\u8d77\u5bf9\u8be5\u80a1\u5b9e\u65bd\u4e34\u65f6\u505c\u724c,"
      "\u4e8e10\u65f631\u5206\u590d\u724c\u3002\u6df1\u5733\u8bc1\u5238\u4ea4\u6613\u62402013\u5e7404\u670826\u65e5")
SH = ("\u672c\u6240\u51b3\u5b9a,\u81ea2013\u5e7406\u670804\u65e509\u65f631\u5206\u5f00\u59cb\u6682\u505cN(600751)\u4ea4\u6613,"
      "\u81ea2013\u5e7406\u670804\u65e510\u65f601\u5206\u8d77\u6062\u590d\u4ea4\u6613\u3002\u4e0a\u6d77\u8bc1\u5238\u4ea4\u6613\u62402013\u5e7406\u670804\u65e5")


def read(body=SZ):
    return audit.extract("000820.SZ", "20130426", "\u76d8\u4e2d\u505c\u724c", body)


def test_stated_zero_is_different_from_unstated_seconds():
    item = read()
    assert item["signed"] and item["start_seconds"] and not item["end_seconds"]
    assert (item["start"], item["end"]) == (34203, 37860)
    second = read(SZ.replace("03\u79d2", "00\u79d2").replace("31\u5206", "31\u520600\u79d2"))
    assert second["start"] == 34200 and second["end"] == 37860 and second["end_seconds"]
    sh = audit.extract("600751.SH", "20130604", "\u76d8\u4e2d\u505c\u724c", SH)
    assert sh["signed"] and not sh["start_seconds"] and not sh["end_seconds"]
    assert (sh["start"], sh["end"]) == (34260, 36060)


def test_repeat_is_one_period_and_unsigned_not_independent():
    item = read()
    other = read(SZ.split("\u3002")[0])
    v = audit.combine([item, item, other])
    interval, = v["periods"]
    assert v["signed"] and not v["conflict"] and interval["copies"] == 3
    assert interval["signed"] == 2 and interval["bodies"] == 2
    assert not audit.combine([other])["signed"]
    assert audit.combine([item, read(SZ.replace("03\u79d2", "04\u79d2"))])["conflict"]


def test_date_does_not_give_a_clock():
    text = "\u8bc1\u5238\u4ee3\u7801:002211)\u4e8e2013\u5e744\u67082\u65e5\u4e34\u65f6\u505c\u724c,\u5f85\u516c\u53f8\u901a\u8fc7\u6307\u5b9a\u5a92\u4f53\u62ab\u9732\u76f8\u5173\u516c\u544a\u540e\u590d\u724c\u3002\u6df1\u5733\u8bc1\u5238\u4ea4\u6613\u62402013\u5e744\u67082\u65e5"
    row = audit.extract("002211.SZ", "20130402", "\u4e34\u65f6\u505c\u724c", text)
    assert row["missing_time"] and audit.combine([row])["periods"] == []
    assert read("\u672c\u6240\u53ef\u5b9e\u65bd\u7b2c\u4e8c\u6b21\u505c\u724c") is None


@pytest.mark.parametrize("bad", [
    SZ.replace("000820", "000823"), SZ.replace("26\u65e5", "25\u65e5"), SZ.replace("03\u79d2", "75\u79d2"),
    SZ.replace("09\u65f6", "07\u65f6"), SZ+SZ,
])
def test_reject_changed_identifier_date_time_and_multiple(bad):
    with pytest.raises(DataQualityError):
        read(bad)


def test_linked_body_identity():
    pytest.importorskip("lxml")
    body = ('<title>ABC(000820)\u91cd\u5927\u4e8b\u9879\u5907\u5fd8</title><table><tr id="tr2">'
            '<td class="e1">2013-04-26</td><td class="e2">\u76d8\u4e2d\u505c\u724c</td></tr>'
            '<tr id="more2"><td class="e1">'+SZ+'</td></tr></table><a href="bw_18.shtml">next</a>')
    dates, links, items = audit.content(body.encode("gb18030"), "000820.SZ", "20130426")
    assert links == [18] and dates == ("20130426", "20130426") and items == [("\u76d8\u4e2d\u505c\u724c", SZ)]
    with pytest.raises(DataQualityError):
        audit.content(body.replace("more2", "more1").encode("gb18030"), "000820.SZ", "20130426")


def test_registered_page_range(tmp_path):
    assert audit.pin(audit.REGISTER) == audit.SELECTION
    assert audit.task("600751.SH", "20130604", 27)[-1].endswith("/bw_27.shtml")
    with pytest.raises(DataQualityError):
        audit.task("600751.SH", "20130604", 28)
    with pytest.raises(DataQualityError):
        audit.task("600751.SH", "20130605", 27)
    with pytest.raises(DataQualityError):
        audit.capture(tmp_path, authorization=None, stage=1)
