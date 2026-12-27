"""Negative controls for the two reported versions and the January-to-September coupon diagnostic."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_september_checks as study
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_september_exceptions import CASES, summarize


def books():
    values = [12000, 3000, None, 100, 9100, 500, 600, 9000, 900, 8100, 7600, 500]
    old = {key: [v] * 4 for key, v in zip(study.ROLES, values, strict=True)}
    old["minority"][3] -= 25
    new = deepcopy(old)
    new["fair"][3] = -25
    for name in ("operating", "total", "net"):
        new[name][3] -= 25
    return old, new


def test_one_changed_comparison_without_a_changed_parent():
    old, new = books()
    result = study.revision(old, new)
    assert not result["first"][-1]["allocation"]
    assert result["first"][-1]["fair_match"] is None
    assert result["later"][-1]["fair_match"] and result["later"][-1]["allocation"]
    assert result["difference"] == amount(-25) and result["same_parent"]
    assert result["changes"] == {k: [4] for k in ("fair", "operating", "total", "net")}
    with pytest.raises(DataQualityError):
        study.revision(new, old)
    old["fair"][3] = 0
    with pytest.raises(DataQualityError):
        study.revision(old, new)


@pytest.mark.parametrize("name", study.ROLES)
def test_reject_any_unexplained_change_in_another_column(name):
    old, new = books()
    new[name][1] = (new[name][1] or 0) + 1
    with pytest.raises(DataQualityError):
        study.revision(old, new)


def test_verify_independent_cents_even_when_native_words_are_joined():
    title = study.SECTIONS[7]
    fields = ["1,000.00", "10,000.25", "-101.50", "101.10"]
    row = dict(physical=[title, *fields], title=title + "".join(fields), split=False)
    assert study.four_cells(row, title) == [100000, 1000025, -10150, 10110]
    with pytest.raises(DataQualityError):
        study.four_cells(dict(row, split=True), title)
    with pytest.raises(DataQualityError):
        study.four_cells(dict(row, title=row["title"].replace("-101", "101")), title)
    with pytest.raises(DataQualityError):
        study.four_cells(dict(row, physical=[title, *fields[:3], ""]), title)
    with pytest.raises(DataQualityError):
        study.four_cells(row, study.SECTIONS[2])


def test_full_month_nominal_is_a_diagnostic_and_uses_the_instrument_dates():
    assert study.nominal("20140930")[0] == 49_500_000 * 100
    assert study.nominal("20150331")[0] == 39_662_500 * 100
    assert study.nominal("20160630")[0] == 79_325_000 * 100
    assert study.nominal("20160930")[0] == 118_987_500 * 100
    for bad in ("20130930", "20161231", "20170331", "20160929"):
        with pytest.raises(DataQualityError):
            study.nominal(bad)
    compare = study.definitions("20150930", [11_898_750_009, 8], [9, 8, 7])
    assert compare["current"]["exact"] and not compare["prior"]["exact"]
    assert compare["prior"]["same"] and compare["before"] == amount(7)
    assert compare["before_differs"]
    # Never replace a printed prior with the other version that would fit the diagnostic.
    compare = study.definitions("20150930", [11_898_750_009, 4_950_000_008], [9, 7, 8])
    assert not compare["prior"]["exact"]
    with pytest.raises(DataQualityError):
        study.definitions("20150930", [11_898_750_009, 8], [9, None])


def test_release_day_currency_adjustment_and_before_column():
    title = "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf\u8c03\u6574\u540e\u8c03\u6574\u524d(%)\u8425\u4e1a\u6536\u5165"
    text = (title + study.DISCLOSED + "1,235.781,117.111,024.0010.62\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664")
    assert study.summary([text], 1, "20150331", True)[0] == [123578, 111711, 102400]
    for new in (text.replace("\u4eba\u6c11\u5e01", "\u7f8e\u5143"), text.replace("\u8c03\u6574\u540e\u8c03\u6574\u524d", "\u8c03\u6574\u524d\u8c03\u6574\u540e"),
                text.replace("1,117.11", ""), text.replace("1,117.11", "- 1,117.11"),
                text.replace("1,024.00", ""), text + text):
        with pytest.raises(DataQualityError):
            study.summary([new], 1, "20150331", True)
    with pytest.raises(DataQualityError):
        study.summary([text], 1, "20150331", False)
    assert len(CASES) == 9
    assert [d[2] for d in CASES.values() if d[0] == "600735"] == ["20131031", "20131102"]


def test_same_quarter_restated_in_next_report_is_not_an_independent_year():
    data = {str(i): dict(period=k, definitions=study.definitions(k, [10, 10], [8, 8]))
            for i, k in enumerate(["20150331", "20150630", "20150930", "20160331", "20160630", "20160930"])}
    data["other"] = dict(duplicate=True)
    result = summarize(data)
    assert result["counts"] == {"unexplained": 12} and len(result["repeated"]) == 3
    assert all(all(r.values()) for r in result["repeated"].values())
    data["3"]["definitions"]["prior"]["summary"] = amount(4)
    assert not summarize(data)["repeated"]["20160331"]["summary"]
