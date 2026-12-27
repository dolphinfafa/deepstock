"""A date in an audit note does not establish a quarterly income statement."""
import pytest

from scripts import report_cn_ipo_coverage as ipo


def test_september_hits_have_named_context():
    notes = [""] * 46
    notes[45] = "\u94f6\u884c\u627f\u5151\u6c47\u79682010\u5e743\u670831\u65e52010\u5e749\u670830\u65e5"
    book = [""] * 65
    book[64] = "2010\u5e749\u670820\u65e5,\u5927\u8fde\u88c5\u5907\u5236\u9020\u6295\u8d44"
    assert ipo.mentions({ipo.AUDIT: notes, ipo.PROSPECTUS: book}) == [
        [ipo.AUDIT, 46, "bill"], [ipo.PROSPECTUS, 65, "shareholder"]]
    notes[45] = "\u5408\u5e76\u5229\u6da6\u88682010\u5e749\u670830\u65e5"
    with pytest.raises(ValueError, match="September"):
        ipo.mentions({ipo.AUDIT: notes})


@pytest.mark.parametrize("text", ["2010\u5e741-9\u6708", "2010\u5e74\u524d\u4e09\u5b63\u5ea6", "2010\u5e749\u670830\u65e5", "2010-09-30",
                                  "2010\u5e741\u6708\u81f39\u6708", "2010\u5e74\u7b2c\u4e09\u5b63\u5ea6", "20100930", "2010\u5e741\u20149\u6708"])
def test_review_an_additional_mention(text):
    with pytest.raises(ValueError, match="September"):
        ipo.mentions({ipo.LISTING: [text]})


def test_different_period_is_not_a_match():
    assert ipo.mentions({ipo.AUDIT: ["2010\u5e741-6\u6708", "2011\u5e741-9\u6708"]}) == []
