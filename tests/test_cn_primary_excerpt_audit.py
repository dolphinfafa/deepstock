"""Keep revised and comparative dates separate from the original requested publications."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_primary_excerpt_audit as data


def test_quarterly_body_and_full_report_are_different_leads():
    key = "002228", "20180930"
    assert data.article(*key, "2018\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u6b63\u6587", "x.pdf") == "current"
    assert data.article(*key, "2018\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", "x.pdf") == "current_full"
    assert data.article(*key, "2018\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u6458\u8981", "x.pdf") == "unrelated"
    with pytest.raises(DataQualityError):
        data.article(*key, "2018\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u6b63\u6587\uff08\u5df2\u53d6\u6d88\uff09", "x.pdf")


def test_comparison_does_not_create_an_earlier_publication():
    key = "603863", "20190331"
    assert data.article(*key, "2020\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u6b63\u6587", "x.pdf") == "comparative"
    assert data.article(*key, "2020\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u5168\u6587", "x.pdf") == "comparative_full"
    assert data.article(*key, "2019\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a", "x.pdf") == "unrelated"
    assert data.article("002450", "20190331", "other", "1206457842.PDF") == "correction"


def test_cannot_replace_the_source_with_a_different_month(tmp_path, monkeypatch):
    bad = dict(code="002450.SZ", cutoff="20190731", facts=dict(finding="no_stamped_report"), normal=True)
    monkeypatch.setattr(data, "residual", lambda base: [bad])
    monkeypatch.setattr(data, "load", lambda *args: {"records": []})
    field = dict(key=["002450.SZ", "20190331", "20190731", "x"], paths=dict(exact=[]),
                 exact="absent", alternative="lead")
    monkeypatch.setattr(data, "advanced", lambda _: (("002450.SZ", "20190731"), field))
    with pytest.raises(DataQualityError, match="Earlier"):
        data.cases(tmp_path)
