"""Printed shares are meaningful only in a single dated, unscaled statement."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_control_publication_balance import before, proposals


PHRASE = "\u622a\u81f3\u672c\u516c\u544a\u53d1\u5e03\u4e4b\u65e5\uff0c\u516c\u53f8\u603b\u80a1\u672c\u4e3a1,000\u80a1\uff0c\u5c1a\u672a\u89e3\u9664\u9650\u552e\u7684\u80a1\u4efd\u6570\u91cf\u4e3a200\u80a1\u3002"


def test_publication_counts_and_later_comparison():
    row = before(PHRASE)
    assert row == dict(issued=1000, limited=200, open=800)
    result = proposals(row, 150, 45, dict(issued=1000, limited=155, open=845))
    assert result["prior"]["same"] == result["nominal"]["same"] == ["issued"]
    assert result["actual"]["same"] == ["issued", "limited", "open"]
    assert len({tuple(v["markers"]) for v in result.values()}) == 3


@pytest.mark.parametrize("text", [PHRASE*2, PHRASE.replace("\u80a1\uff0c", "\u4e07\u80a1\uff0c"), PHRASE.replace("200", "1,200"),
                                  PHRASE.replace("1,000", "1,00"), PHRASE.replace("\u5c1a\u672a", "")])
def test_no_duplicate_scaled_or_invalid_candidate(text):
    with pytest.raises(DataQualityError):
        before(text)


def test_distinct_totals():
    row = before(PHRASE)
    for proposal in (dict(row, issued=1001), dict(row, limited=100)):
        with pytest.raises(DataQualityError):
            proposals(row, 10, 8, proposal)
