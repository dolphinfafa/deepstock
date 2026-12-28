import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_monthly_special_prices import compare_quote, paired, read_price, separate


def separation():
    prefix = "\u4e1c\u5317\u9ad8\u901f\u80a1\u7968\u9000\u5e02\u524d\u6700\u540e\u4e00\u4e2a\u4ea4\u6613\u65e5\u7684\u6536\u76d8\u4ef7\u4e3a3.87\u5143/\u80a1\u3002"
    field = "\u9690\u542b\u7684\u672c\u516c\u53f8\u80a1\u7968\u4ef7\u683c\u7ea6\u4e3a"
    return ("\u5f00\u76d8\u53c2\u8003\u4ef7\u683c" + prefix + "\u51c0\u5229\u6da6" + field + "1.80\u5143/\u80a1\u3002\u51c0\u8d44\u4ea7" + field + "2.36\u5143/\u80a1\u3002"
            + "\u53d6\u7b97\u672f\u5e73\u5747,\u4e0a\u8ff0\u4e1c\u5317\u9ad8\u901f\u80a1\u7968\u6536\u76d8\u4ef7" + field + "2.08\u5143/\u80a1\u3002"
            + "\u8be5\u4ef7\u683c\u4e3a\u8ba1\u7b97\u672c\u516c\u53f8\u80a1\u7968\u9996\u65e5\u5f00\u76d8\u96c6\u5408\u7ade\u4ef7\u9636\u6bb5\u6709\u6548\u7533\u62a5\u4ef7\u683c\u7684\u4f9d\u636e,\u5373\u672c\u516c\u53f8\u80a1\u7968\u9996\u65e5\u5f00\u76d8\u7684\u53c2\u8003\u4ef7")


def test_split_is_not_a_price_guess():
    value = separate(separation())
    assert value["value"] == 208 and value["prior"] == 387 and value["bounds"] is None
    assert compare_quote(value, dict(pre_close=2.08)) is None
    paired(value, dict(value, value=179, parts=[207, 151]))
    with pytest.raises(DataQualityError):
        paired(value, dict(value, value=179, parts=[151, 207]))
    with pytest.raises(DataQualityError):
        compare_quote(value, dict(pre_close=1.80))


@pytest.mark.parametrize("before,after", [
    ("2.08", "2.07"), ("2.36", "2.37"), ("\u53c2\u8003\u4ef7", "\u4f30\u503c"), ("1.80", "1.800"), ("\u53d6\u7b97\u672f\u5e73\u5747", "\u91c7\u7528\u4f30\u8ba1"),
])
def test_every_component_and_role_are_required(before, after):
    with pytest.raises(DataQualityError):
        separate(separation().replace(before, after))


@pytest.mark.parametrize("symbol,page,role", [
    ("600023.SH", "\u53d1\u884c\u4ef7\u683c:5.53\u5143/\u80a1\u4e09\u3001\u53d1\u884c\u65b9\u5f0f:\u53d1\u884cA\u80a1\u80a1\u4efd\u6362\u80a1\u5438\u6536\u5408\u5e76\u6d59\u6c5f\u4e1c\u5357\u53d1\u7535\u80a1\u4efd\u6709\u9650\u516c\u53f8", "issue_only"),
    ("601992.SH", "\u91d1\u9685\u80a1\u4efd\u6362\u80a1\u4ef7\u683c(9.00\u5143/\u80a1)", "exchange_only"),
])
def test_other_prices_cannot_authorize_an_auction(symbol, page, role):
    result = read_price(symbol, "merger", page)
    assert result["role"] == role and result["bounds"] is None
    with pytest.raises(DataQualityError):
        read_price(symbol, "merger", page+"\u5f00\u76d8\u53c2\u8003\u4ef7")
    with pytest.raises(DataQualityError):
        read_price(symbol, "merger", page+page.replace("9.00", "8.00").replace("5.53", "5.55"))


def test_opening_condition_and_both_range_endpoints():
    page = ("\u4e0a\u5e02\u9996\u65e5\u5f00\u76d8\u53c2\u8003\u4ef7(\u5373\u65f6\u884c\u60c5\u663e\u793a\u7684\u524d\u6536\u76d8\u4ef7)\u6839\u636e\u6362\u80a1\u5408\u5e76\u786e\u5b9a\u4e3a9.82\u5143/\u80a1;"
            "\u4e0a\u5e02\u9996\u65e5\u4e0d\u5b9e\u884c\u4ef7\u683c\u6da8\u8dcc\u5e45\u9650\u5236\u3002\u96c6\u5408\u7ade\u4ef7\u9636\u6bb5\u7684\u80a1\u7968\u4ea4\u6613\u7533\u62a5\u4ef7\u683c\u4e0d\u9ad8\u4e8e\u524d\u6536\u76d8\u4ef7\u683c\u7684900%,\u5e76\u4e14\u4e0d\u4f4e\u4e8e\u524d\u6536\u76d8\u4ef7\u683c\u768450%")
    result = read_price("601155.SH", "merger", page)
    assert result["bounds"] == [491, 8838]
    for open_value in (4.91, 9.82, 88.38):
        assert compare_quote(result, dict(pre_close=9.82, open=open_value)) == "inside"
    with pytest.raises(DataQualityError):
        compare_quote(result, dict(pre_close=9.82, open=4.90))
    with pytest.raises(DataQualityError):
        read_price("601155.SH", "merger", page.replace("900%", "200%"))
    with pytest.raises(DataQualityError):
        read_price("001965.SZ", "merger", page)
