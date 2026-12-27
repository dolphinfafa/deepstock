"""YTD layout, current ownership and precision before supplier comparison."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_original_supplement import BANK, LISTED, amount, certify, decode, interval, summaries


def test_current_ytd_in_either_column():
    first = "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b(1-9\u6708)\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b(1-9\u6708)"
    second = "\u672c\u62a5\u544a\u671f(7-9\u6708)\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b(1-9\u6708)"
    subject = LISTED + "(\u5143) 1,234.56 -8,900.01 3.01%"
    for title, cents, pos in ((first, 123456, 0), (second, -890001, 1)):
        row, = summaries([title + "\n" + subject], "000001", "20120930")
        assert row["printed"] == amount(cents) and row["column"] == pos
        assert row["step"] == 1 and not row["split"]
    assert interval("2012\u5e747-9\u6708\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)2012\u5e741-9\u6708\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)", "20120930") == 1
    assert interval("2013\u5e747-9\u6708\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)2013\u5e741-9\u6708\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)", "20120930") is None
    assert not summaries([second + "\n" + subject], "000001", "20120630")


def test_ytd_excludes_a_standalone_quarter_and_secondary_profit():
    head = "\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e\u5355\u4f4d:\u51432012\u5e742011\u5e74\n"
    line = LISTED + " 1234.56 -8,765.43"
    assert summaries([head + line], "000001", "20121231")
    for t in ("\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6570\u636e", "\u7b2c\u56db\u5b63\u5ea6", "\u9884\u6d4b"):
        assert not summaries([head + t + "\n" + line], "000001", "20121231")
    for t in ("\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca", "\u5f52\u5c5e\u4e8e\u5c11\u6570\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"):
        assert not summaries([head + t + line], "000001", "20121231")
    assert not summaries([head.replace("\u5355\u4f4d:\u5143", "\u5355\u4f4d:\u5343\u5143") + line], "000001", "20121231")


def test_displayed_integer_or_decimal_is_never_exact_fen():
    head = "\u4eba\u6c11\u5e01\u767e\u4e07\u5143\n\u672c\u62a5\u544a\u671f2012\u5e747-9\u6708\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b2012\u5e741-9\u6708\n"
    row, = summaries([head + BANK + " 3,456 -7,891 2.00"], "600036", "20120930")
    assert row["step"] == 100000000 and row["printed"] == amount(-789100000000)
    assert decode("1,234.50 1,000.10", 100000000, 0) == (123450000000, 1000000)
    assert decode("1,234 1.15 -2,233 4.15", 100000, 2) == (-223300000, 100000)
    assert not decode("1,234 - 2,233", 100000, 1)
    assert not decode("1,234 2,233 -1,000", 100000, 2)
    for line in ("(1,222.77)", "- 1,222.77", "1,222.77%", "1,222.777", "1,222.77 %", "1,22.77"):
        assert not decode(line, 100, 0)


def test_second_view_requires_a_continuous_independent_cell():
    prefix = "\u672c\u62a5\u544a\u671f\u4e0a\u5e74\u540c\u671f\n" + LISTED + "(\u5143)\n"
    def read(text):
        return summaries([prefix + text], "000001", "20130331")
    one, two = read("2,543.20 1,234.00"), read("\n".join("2,543.20"))
    assert two[0]["split"]
    assert certify([one, two], {}) == (1, amount(254320), [1])
    assert certify([two, two], {}) == certify([one, []], {}) == (None, None, [])
    assert not read("-\n2,543.20 1,234.00")
    with pytest.raises(DataQualityError, match="Conflicting"):
        certify([one, read("-2,543.20 1,234.00")], {})
    with pytest.raises(DataQualityError):
        certify([one, two], {"conflict": [True]})
