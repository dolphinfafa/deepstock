"""Assignment joins must preserve the original role and filing."""
import pytest

from deepstock.data.store import DataQualityError

from scripts.report_us_h2_later_evidence import join, summarize


DIRECT = dict(question="q", role="cfo", status="original", timing=[dict(attached=True)], named=True)
ORIGINAL = dict(filing="o", uses=[DIRECT, dict(DIRECT, question="r"), dict(role=None),
                                   dict(DIRECT, timing=[], role="ceo")])
LATER = dict(filing="o", days=40, later=[], original=dict(cfo=True, ceo=False), dated=dict(cfo=1),
             outside=dict(cfo=1, ceo=0))


def test_distinguish_uses_and_censored_filings():
    result = join(ORIGINAL, LATER)
    answer = summarize([result], "cfo", "attached")
    assert answer["coverage"]["filings"] == 1 and answer["uses"] == 2 and answer["outside"] == 1
    assert answer["full"]["filings"] == 0
    assert summarize([result], "ceo", "indirect")["uses"] == 1
    assert summarize([result], "ceo", "named")["uses"] == 0
    assert summarize([result], "ceo", "direct")["uses"] == 0


@pytest.mark.parametrize("change", [
    dict(filing="p"), dict(days=91), dict(days=-1), dict(original=dict(cfo=False)), dict(dated=dict(cfo=0)),
])
def test_changed_origin(change):
    with pytest.raises(DataQualityError):
        join(ORIGINAL, dict(LATER, **change))
