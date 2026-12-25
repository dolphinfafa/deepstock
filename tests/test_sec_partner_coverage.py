"""Verify historical source comparisons on invented records with no private files or API calls."""
from datetime import datetime, timezone
import gzip

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_sec_partner_coverage import (
    WIRE, Native, before_release, canonical, check_news_row, filing_queries, filing_statistics,
    hash_json, mention, news_params, reviewed_release, select_filings,
)


def test_ny_day_bounds_and_hard_stop():
    early = news_params("AAA", "2024-03-11")
    assert early["published_utc.gte"] == "2024-03-04T05:00:00Z"
    assert early["published_utc.lt"] == "2024-03-13T04:00:00Z"
    assert news_params("AAA", "2024-12-31")["published_utc.lt"] == "2025-01-01T05:00:00Z"
    with pytest.raises(DataQualityError):
        news_params("AAA", "2025-03-11")


def test_search_results_require_an_independent_identity_match():
    params = news_params("AAA", "2024-03-11")
    data = {"id": "abc", "tickers": ["AAA"], "published_utc": "2024-03-11T11:00:00Z",
            "article_url": "https://www.globenewswire.com/a", "publisher": WIRE, "insights": False}
    link = {"source": data["article_url"], "clock_et": "07:00", "publication_day": "2024-03-11"}
    stamp = check_news_row(data, params)
    assert reviewed_release(data, link, stamp)
    assert not reviewed_release(data, dict(link, source=link["source"] + "-copy"), stamp)
    assert not reviewed_release(data, None, stamp)
    for bad in (dict(data, tickers=[]), dict(data, published_utc=params["published_utc.lt"]),
                dict(data, insights="yes")):
        with pytest.raises(DataQualityError):
            check_news_row(bad, params)
    with pytest.raises(DataQualityError):
        reviewed_release(data, dict(link, clock_et="06:59"), stamp)
    with pytest.raises(DataQualityError):
        reviewed_release(dict(data, publisher="other"), link, stamp)


def test_consensus_is_a_mention_and_uses_both_timestamps():
    assert mention({"description": "CONSENSUS estimates"})
    assert not mention({"title": "preconsensus", "description": None})
    clock = {"clock_et": "06:45", "publication_day": "2024-02-13",
             "acceptance_utc": "2024-02-13T11:43:01Z"}
    stamp = datetime(2024, 2, 13, 11, 43, tzinfo=timezone.utc)
    assert before_release(stamp, clock)
    assert not before_release(stamp.replace(second=1), clock)
    assert not before_release(stamp, dict(clock, clock_et="06:43"))
    assert before_release(stamp, dict(clock, clock_et="")) is None


def test_offline_archive_checks_both_record_and_request(tmp_path):
    folder = tmp_path / "native"
    folder.mkdir()
    path, params = "/route", {"limit": 4}
    key = hash_json([path, params]) + ".json.gz"
    receipt = {"http": 200, "path": path, "params": params, "more": False, "records": [],
               "sha256": hash_json([])}
    for changes in [dict(more=True), dict(http=403), dict(path="/other"), dict(params={"limit": 1}),
                    dict(records=[1])]:
        (folder / key).write_bytes(gzip.compress(canonical(dict(receipt, **changes))))
        with pytest.raises(DataQualityError):
            Native(tmp_path).read(path, params, "records")
    (folder / key).write_bytes(gzip.compress(canonical(receipt)))
    source = Native(tmp_path)
    assert source.read(path, params, "records") == []
    expected = hash_json([[key, hash_json(receipt)]])
    source.check(expected)
    with pytest.raises(DataQualityError):
        source.read(path, params, "records")
    with pytest.raises(DataQualityError):
        source.check("0" * 64)
    (folder / "surplus.json.gz").write_bytes(b"")
    with pytest.raises(DataQualityError):
        source.check(expected)


def test_accession_issuer_and_filing_date_are_joint_keys():
    rows = [[0, 7, "0000000007-24-000002", "2024-04-01"], [1, 7, "0000000007-24-000017", "2024-05-01"]]
    text, disclosure = list(filing_queries(rows))
    endpoint, _, params, parts = text
    assert endpoint == "text" and params["filing_date.lt"] == "2024-05-02"
    assert params["cik"] == "0000000007" and "form_type" not in disclosure[2]
    data = {"cik": 7, "accession_number": rows[1][2], "filing_date": "2024-05-01"}
    selected = select_filings([data, dict(data, filing_date="2024-04-01")], params, parts)
    assert selected == {0: [], 1: [data]}
    with pytest.raises(DataQualityError):
        select_filings([dict(data, cik=17)], params, parts)
    with pytest.raises(DataQualityError):
        list(filing_queries([[0, 7, rows[0][2], "2025-04-02"]]))


def test_multiple_categories_count_as_one_accession_and_merged_heading_is_separate():
    m = {"accession": "x", "item_heading": "1", "primary_rule": "0", "has_exhibit": "1", "exhibit_rule": "1"}
    record = {"form_type": "8-K", "items_text": "Item 2.02Results of Operations"}
    ev = {"secondary_category": "guidance_and_outlook", "primary_category": "financial_results"}
    r = {"accession": "x", "rule_hits": "increases", "label": "up"}
    result = filing_statistics({0: [record], 1: []}, {0: [ev, ev], 1: []}, {0: m, 1: m}, {0: r})
    assert result["provider_primary"]["heading"] == 0
    assert result["provider_primary"]["heading_allow_joined_words"] == 1
    assert result["provider_labels"]["label_rows"] == 2
    assert result["provider_labels"]["accessions"] == result["provider_labels"]["outlook"] == 1
    assert result["guidance_subset"]["outlook_with_reading_up"] == 1
    assert result["guidance_subset"]["outlook_and_reading_change"] == 1
    assert result["provider_labels"]["outlook_and_exhibit_phrase"] == 1
    assert result["labels_by_decision_quarter"] == {1: {"events": 2, "any_label": 1, "outlook": 1}}
    assert result["text_without_item_heading"] == []
    second = dict(record, items_text="Item 7.01")
    other = filing_statistics({51: [second]}, {51: []}, {51: m}, {})
    assert other["text_without_item_heading"] == [51]
    assert other["labels_by_decision_quarter"][2]["events"] == 1
    with pytest.raises(DataQualityError):
        filing_statistics({0: [record, record]}, {0: []}, {0: m}, {})
    with pytest.raises(DataQualityError):
        filing_statistics({0: [record]}, {}, {0: m}, {})
