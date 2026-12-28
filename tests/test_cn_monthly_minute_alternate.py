import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_monthly_minute_alternate as src


def line(stamp=b"2012-01-31 09:31:00", volume=b"120.0", pause=b"0.0"):
    return b",".join([stamp, b"skip", b"x", b"x", b"x", volume, b"x", b"x", b"x", b"x", b"x", pause, b"x"])+b"\r\n"


def projected(*rows):
    return src.extract(src.HEADER+b"\n"+b"".join(rows), src.PILOT, ["20120131"])[0]


def test_unrelated_dates_never_enter_reader():
    r = projected(b"2007-01-31 ignored,too,few\n", b"2026-01-01 malformed\n", line())
    assert r["rows"] == 1 and r["activity"] == 1 and r["first"] == 571
    assert r["total"] == src.pin([src.PILOT, "20120131", 120])
    assert "factor" not in r and "price" not in r and "close" not in r


@pytest.mark.parametrize("volume", [b"-1", b"NaN", b"1e6", b" 5", b"inf", b'""', b"4,300"])
def test_uncertain_number_fails(volume):
    with pytest.raises(DataQualityError):
        projected(line(volume=volume))


@pytest.mark.parametrize("day", ["20091231", "20210104", "20250101", "2012-01-31"])
def test_only_development_day(day):
    with pytest.raises(DataQualityError):
        src.extract(src.HEADER+b"\n", src.PILOT, [day])


@pytest.mark.parametrize("suffix", [b"09:31:21", b"16:00:00", b"12:00:00", b"09:31"])
def test_unknown_clock(suffix):
    with pytest.raises(DataQualityError):
        projected(line(b"2012-01-31 "+suffix))


def test_incomplete_pause_zero_and_frac():
    r = projected(line(volume=b"", pause=b""), line(b"2012-01-31 10:30:00", b"0"),
                  line(b"2012-01-31 10:31:00", b"0.5", b"1"))
    assert r["grid"] == "partial" and r["missing"] == 1 and r["zero"] == 1
    assert r["fractional"] == r["pause_missing"] == r["paused_active"] == 1
    assert r["first"] == 631 and r["total"] is None and not r["at_1030"]
    assert projected(line(), line())["grid"] == "duplicate" and projected()["grid"] == "missing"
    with pytest.raises(DataQualityError):
        projected(line(pause=b"2"))


def test_correct_240_and_disjoint_auction():
    seq = [(t, 10 if t == 630 else 0, 0) for t in src.CLOCK_240]
    row = src.summary(src.PILOT, src.DAYS[0], seq)
    assert row["grid"] == "complete" and row["first"] == 630 and row["at_1030"]
    assert src.summary(src.PILOT, src.DAYS[0], [(570, 1, 0)]+seq)["grid"] == "other"


@pytest.mark.parametrize("target", ["http://huggingface.co/x", "https://other.example/xet-bridge-us/file",
                                    "https://us.aws.cdn.hf.co/unverified", "https://huggingface.co/path",
                                    "https://huggingface.co@bad.example/xet-bridge-us/path"])
def test_no_unapproved_redirect(target):
    with pytest.raises(DataQualityError):
        src.safe_redirect(target)


def test_separate_date_and_symbol_scope(tmp_path):
    assert src.csv_name(src.PILOT) == "000043.XSHE.csv"
    assert src.csv_name("600455.SH") == "600455.XSHG.csv"
    assert src.pin(src.NAMES) == src.LIST and len(set(src.NAMES)) == 45
    for symbol in ["000043.SZ:1", "0.SH", "../xxx.SZ"]:
        with pytest.raises(DataQualityError):
            src.csv_name(symbol)
    with pytest.raises(DataQualityError):
        src.capture(tmp_path, 2, approval=None)
