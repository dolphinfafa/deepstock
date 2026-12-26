"""Check a registered C1 component, a continuous code change, and ten-year date boundaries."""
from datetime import datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_component_catalog as cat


def record(code, day, title, name="42.PDF"):
    stamp = datetime.fromisoformat(day).replace(tzinfo=timezone(timedelta(hours=8)))
    return [code, "finalpage/" + day + "/" + name, title, int(stamp.timestamp() * 1000), 1]


def test_special_titles_are_document_specific():
    full = record("000758", "2011-08-23", "2O11\u5e74\u534a\u5e74\u5ea6\u62a5\u544a", "59854953.PDF")
    assert cat.fits(full, "20110630")
    assert not cat.fits(full, "20110331")
    assert not cat.fits(record("000758", "2011-08-23", full[2]), "20110630")
    full[2] = "2O11\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u6458\u8981"
    with pytest.raises(DataQualityError):
        cat.fits(full, "20110630")
    assert cat.fits(record("000001", "2011-08-23", "\u67d0\u516c\u53f82011\u5e74\u534a\u5e74\u5ea6\u62a5\u544a"), "20110630")
    for title in ("\u5173\u4e8e2011\u5e74\u534a\u5e74\u5ea6\u62a5\u544a", "2011\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u6458\u8981", "2011\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\uff08\u82f1\u6587\uff09"):
        assert not cat.fits(record("000001", "2011-08-23", title), "20110630")


def test_use_only_the_matching_issuer_before_the_cutoff_and_after_period_end():
    entry = record("001872", "2018-12-26", "2017\u5e74\u5e74\u5ea6\u62a5\u544a")
    assert cat.qualify(entry, "000022", "20171231", "20181227")
    assert not cat.qualify(entry, "000022", "20171231", "20181226")
    for c, d in [("001872", "2018-12-25"), ("000022", "2018-12-26"), ("000043", "2018-12-26")]:
        with pytest.raises(DataQualityError):
            cat.qualify(record(c, d, "2017\u5e74\u5e74\u5ea6\u62a5\u544a"), "000022", "20171231", "20190131")
    assert cat.spans("000022", [("20171231", None, None, ["20190131"])]) == [
        ("000022", "20180101", "20181225"), ("001872", "20181226", "20190131")]


def test_lookups_deduplicate_terms_and_keep_late_comparisons_separate():
    rows = [{"c": "001872.SZ", "category": "strict", "cut": cut,
             "terms": [["annual", "20171231", "20180307", "a" * 64, "feed", None],
                       ["interim", "20170331", "20180429", "b" * 64, "prior_comparison", None]]}
            for cut in ("20180531", "20180629")]
    keys = cat.terms(rows, ("strict",))
    assert keys == {"000022": [["20171231", "20180307", "a" * 64, ["20180531", "20180629"]]]}
    assert not cat.terms(rows, ("same_amount",))
    rows[0]["cut"] = "20180307"
    with pytest.raises(DataQualityError):
        cat.terms(rows, ("strict",))
