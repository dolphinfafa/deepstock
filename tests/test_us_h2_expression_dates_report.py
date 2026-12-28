"""Keep distinct quotation indices and the prior direct-role assignments."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_us_h2_expression_dates import ROLES, counts, joined, same


def sample():
    empty = {k: [] for k in ROLES}
    scopes = dict(section=empty, body=empty)
    old = dict(question=0, office="cfo", location="body", status="unique", named=True, paired=True,
               earlier=False, headline=False, corroborating=False,
               expressions=[dict(syntax="future", flags=dict(effective=False, effective_date=False))])
    mention = dict(kind="after_role_on", quality="valid", after_marker=False, filed="after", report="after")
    observation = dict(attached=True, syntax="future", effective=False, conflict=False, common=False,
                       both_dated=False, mentions=[mention])
    new = dict(location="body", status="unique", offices=dict(empty, cfo=[observation]))
    return (dict(filing="f", scope=scopes, records=[old, dict(old, office="ceo", expressions=[])]),
            dict(filing="f", chronology="on", scope=scopes, questions=[new]))


def test_shared_quote_keeps_both_uses():
    entry = joined(*sample())
    assert [v["role"] for v in entry["uses"]] == ["cfo", "ceo"]
    result = counts(dict(records=[entry]))
    assert result["total"]["uses"] == 2 and result["total"]["direct"] == 1
    assert result["linked"]["after_role_on"] == 1


def test_missing_or_wrong_quotation():
    old, new = sample()
    for edited in (dict(new, filing="g"), dict(new, questions=[]), dict(new, questions=new["questions"]*2)):
        with pytest.raises(DataQualityError):
            joined(old, edited)
    new["questions"][0]["location"] = "section"
    with pytest.raises(DataQualityError):
        joined(old, new)


def test_unsupported_chronology_and_false_agreement():
    old, new = sample()
    values = new["questions"][0]["offices"]["cfo"]
    baseline = old["records"][0]["expressions"]
    for v in (dict(values[0], syntax="past_or_perfect"), dict(values[0], effective=True),
              dict(values[0], common=True)):
        with pytest.raises(DataQualityError):
            same([v], baseline)
