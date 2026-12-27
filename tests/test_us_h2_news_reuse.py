"""Do not mistake a common ticker, another filing, or two share classes for a repeated field."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_us_h2_news_reuse import field_tags, join, summary


def test_attachment_zero_and_unmatched_origins_are_distinct():
    attachments = [dict(office=["cfo"], common=[], release=True)]
    assert field_tags([0], attachments) == ["attachment", "office", "release"]
    for tag in ([0, 0], [-1], [False], [1], ["other"], []):
        with pytest.raises(DataQualityError):
            field_tags(tag, attachments)


def test_each_field_can_be_reused_without_deduplicating_separate_pairs():
    key = ["0000000001", "0000000001-24-000002", "2024-01-02"]
    token = [48, "a" * 64]
    mapping = {k: {"title": {"ref": token}, "description": {"ref": None}} for k in ("a", "b")}
    public = dict(filing=key, direct=["ceo"], exhibits=[dict(office=[], common=[], release=True)],
                  hits=[[token, [0]]])
    source = dict(filing=key, classes=2, articles=[
        dict(key=k, wire=True, at="before", unrelated=False, status=dict(together=False, explicit=False))
        for k in mapping])
    row = join([key, [token]], mapping, source, public)
    empty = dict(row, articles=[], exhibits=0, classes=0, primary=False)
    result = summary([row, empty])
    assert result["matches"]["title"] == result["matches"]["wire"] == 2
    assert result["pairs"]["repeat"] == 2 and result["filings"]["repeat"] == 1
    assert result["by_grammar"]["primary"]["repeat"] == 1
    assert result["availability"] == {"exhibit_news": 1, "unattached_no_symbol": 1}
    with pytest.raises(DataQualityError):
        join([key, []], mapping, source, public)
    with pytest.raises(DataQualityError):
        join([key, [token]], mapping, source, dict(public, filing=["other"]))
