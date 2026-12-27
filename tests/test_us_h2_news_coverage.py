"""Synthetic historical events. Never join different news records, fields or instruments."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.capture_us_h2_news import plans
from scripts import report_us_h2_news_coverage as news


ACCEPTED = "2024-01-03T05:00:00+00:00"


def row(day="2024-01-02", tickers=("AAA",)):
    return dict(filing=["0000000001", day, day], symbols=list(tickers))


def sample(key="a", stamp="2024-01-01T05:00:00Z", **kwargs):
    return dict(dict(id=key, published_utc=stamp, title="We appointed a new CEO", description="Another resigned.",
                     tickers=["AAA"], article_url="https://news.example/article/" + key,
                     publisher=dict(name="test")), **kwargs)


def packets(queue, results):
    return {news.pin(q): dict(params=q["params"], results=results) for q in queue}


def test_exact_inclusive_start_and_exclusive_end_after_merge():
    rows = [row(), row("2024-01-05")]
    queue = plans(rows)
    assert len(queue) == 1
    articles = [sample("a", "2023-12-26T05:00:00Z"), sample("b"), sample("c", "2024-01-04T05:00:00Z")]
    mapping, originals, urls = news.expand(rows, queue, packets(queue, articles))
    assert mapping == {(0, "AAA"): ["a", "b"], (1, "AAA"): ["b", "c"]}
    assert len(originals) == len(urls) == 3
    with pytest.raises(DataQualityError):
        news.expand(rows, queue, packets(queue, [sample("d", "2024-01-07T05:00:00Z")]))
    with pytest.raises(DataQualityError):
        news.expand(rows, queue, packets(queue, [sample(), sample()]))


def test_two_classes_do_not_duplicate_a_story_or_lose_missing_observations():
    rows = [row(tickers=["AAA", "A.B"]), row("2024-01-05", []), row("2024-01-08", ["Z"])]
    queue = plans(rows)
    item = sample(tickers=["AAA", "A.B"])
    data = packets(queue, [item])
    data[news.pin(queue[-1])]["results"] = []
    links, originals, _ = news.expand(rows, queue, data)
    results = news.per_filing(rows, [dict(r, accepted=ACCEPTED) for r in rows], links, originals)
    totals = news.counts(results)
    assert totals["type"] == {"article": 1, "no_article": 1, "no_symbol": 1}
    assert results[0]["uses"] == 2 and len(results[0]["articles"]) == totals["hits"]["no_other_symbol"] == 1
    assert totals["hits"]["split"] == 1 and not totals["hits"]["together"]
    assert totals["by_field"]["title"]["office"] == totals["by_field"]["description"]["departure"] == 1
    data[news.pin(queue[0])]["results"] = [dict(item, title="conflicting title")]
    with pytest.raises(DataQualityError):
        news.expand(rows, queue, data)


def test_compare_instants_without_assigning_a_lead_to_equal_clocks():
    assert news.lag("2024-01-03T00:00:00-05:00", ACCEPTED) == ("equal", 0)
    assert news.lag("2024-01-03T04:59:59Z", ACCEPTED) == ("before", -1)
    assert news.lag("2024-01-03T05:00:01Z", ACCEPTED) == ("after", 1)
    with pytest.raises(DataQualityError):
        news.lag("2024-01-03T05:00:01", ACCEPTED)


def test_wire_requires_both_domain_and_publisher():
    item = sample(publisher=dict(name=news.WIRE), description=None)
    with pytest.raises(DataQualityError):
        news.review(item, {"AAA"}, ACCEPTED)
    item["article_url"] = "https://www.globenewswire.com/example"
    checked = news.review(item, {"AAA"}, ACCEPTED)
    assert checked["wire"] and checked["no_description"]
    assert "title" not in checked and "description" not in checked
    with pytest.raises(DataQualityError):
        news.review(item, {"Z"}, ACCEPTED)
