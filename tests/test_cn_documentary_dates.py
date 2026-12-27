"""Check the independent witness, old exchange symbol and explicitly separate later notices."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_documentary_dates as dates


def evidence(code, date, period, source, token="a", key="123"):
    paper = dates.document(f"finalpage/{date[:4]}-{date[4:6]}-{date[6:]}/{key}.PDF",
                           date, "9" * 64, [1, 3])
    return dates.fact(code, "20120229", period, date, token * 64, source, [paper])


def test_annual_only_and_same_day():
    code = "600087.SH"
    docs = {"current": evidence(code, "20110304", "20101231", "former_original")}
    assert dates.cutoff_terms((code, "20110305"), docs, {}) == docs
    with pytest.raises(DataQualityError):
        dates.cutoff_terms((code, "20110304"), docs, {})
    docs["current"]["citations"].append({"issued": "20110401"})
    with pytest.raises(DataQualityError):
        dates.cutoff_terms((code, "20110331"), docs, {})


def test_previously_matched_comparison_does_not_move(monkeypatch):
    code = "601268.SH"
    key = (code, "20120131")
    docs = dict(current=evidence(code, "20111025", "20110930", "former_original"),
                annual=evidence(code, "20110222", "20101231", "former_original", token="b"),
                interim=evidence(code, "20111025", "20100930", "former_comparative"))
    item = dict(code=code, issued="20101022", path="finalpage/2010-10-22/456.PDF", token="a" * 64,
                receipt=["5" * 64], period="20100930", pages=[1, 12])
    monkeypatch.setattr(dates, "ORIGINAL", dates.pin(item))
    result = dates.cutoff_terms(key, docs, item)
    assert result["interim"]["published"] == "20101022"
    assert docs["interim"]["published"] == "20111025"
    assert dates.identify(key, "earlier_original_verified", result) == "independent_original"
    item["token"] = "c" * 64
    monkeypatch.setattr(dates, "ORIGINAL", dates.pin(item))
    with pytest.raises(DataQualityError):
        dates.cutoff_terms(key, docs, item)
    with pytest.raises(DataQualityError):
        dates.cutoff_terms(key, {"current": docs["current"]}, item)


def test_prior_comparison_is_on_the_following_release_date_only():
    key = ("601558.SH", "20120131")
    docs = dict(current=evidence(key[0], "20111031", "20110930", "feed"),
                annual=evidence(key[0], "20110406", "20101231", "feed"),
                interim=evidence(key[0], "20111031", "20100930", "prior_comparison", key="60140358"))
    assert dates.identify(key, "prior_comparison_only", dates.cutoff_terms(key, docs, {})) == "comparative_only"
    with pytest.raises(DataQualityError):
        dates.identify((key[0], "20120411"), "prior_comparison_only", docs)
    docs["interim"]["published"] = "20101031"
    with pytest.raises(DataQualityError):
        dates.identify(key, "prior_comparison_only", docs)


def test_exchange_at_publication_and_forecast_copy():
    key = ("001872.SZ", "20180531")
    initial = dict(code="000022.SZ", period="20180331", published="20180427")
    assert dates.identify(key, "different_comparative", {"current": initial}) == "restated_basis"
    with pytest.raises(DataQualityError):
        dates.identify(key, "different_comparative", {"current": dict(initial, code=key[0])})
    current = dict(period="20120630", published="20120816", citations=[
        dict(path="61427693.PDF", issued="20120816"), dict(path="61440884.PDF", issued="20120818")])
    assert dates.identify(("002052.SZ", "20120831"), "cancellation_warning", {"current": current}) == "forecast_notice"
    with pytest.raises(DataQualityError):
        dates.identify(("002052.SZ", "20120818"), "cancellation_warning", {"current": current})


def test_no_later_metadata_on_lookup():
    rows = [dict(code=str(i), cutoff="20120330", terms={}, status="annual_unavailable") for i in range(240)]
    packet = dict(originals=rows, retrospective=[dict(mode="annual_later")])
    assert dates.describe(packet, "38", "20120330") == {"record": rows[38]}
    for args in (("38", None), (None, "20120330"), ("38", "20120430")):
        with pytest.raises(DataQualityError):
            dates.describe(packet, *args)
