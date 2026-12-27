"""Aggregate anonymous evidence by tagged office and use without assigning people."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_us_h2_quote_grammar import counts, joined


def sample():
    common = dict(status="unique", location="section")
    tag = dict(**common, question=0, office="cfo", original={"explicit": True}, provider={"explicit": True},
               context=dict(exhibit_direct=True, news_before=False, same_title_before=False))
    fact = dict(**common, board=False, offices={"cfo": dict(literal=True, exhibit=True, named=True,
                                                            unique_both=False, repeated=False)})
    return dict(filing=[1], records=[tag, dict(tag, office=None)]), dict(filing=[1], comparisons=[fact])


def test_repeated_question_retains_each_row_one_direct_count():
    record = joined(*sample())
    r = counts(dict(records=[record]))
    assert r["uses"]["uses"] == 2 and r["direct"]["named"] == 1
    assert not r["direct"]["unique_both"] and r["documents"]["cfo"] == 1


def test_changed_roles_and_incomplete_questions_rejected():
    original, prior = sample()
    prior["comparisons"][0]["offices"]["cfo"]["exhibit"] = False
    with pytest.raises(DataQualityError):
        joined(original, prior)
    original, prior = sample()
    prior["comparisons"] *= 2
    with pytest.raises(DataQualityError):
        joined(original, prior)
