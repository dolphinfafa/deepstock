"""Link each classification use to the correct item without collapsing duplicate citations."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_us_h2_quote_owner import counts, joined
from scripts.us_h2_quote_owner import classify, expressions


def fixture():
    s = "She will resign as CFO."
    result = classify(s, expressions(s))
    original = dict(filing="key", scope={"body": result, "section": result},
                    questions=[dict(location="section", status="unique", offices=result)])
    hits = dict(literal=True, stable=True, named=False, unique_both=False, exhibit=True)
    claim = dict(location="section", status="unique", question=0, role="cfo", direct=True, findings={"cfo": hits},
                 earlier=False, headline=False)
    return dict(filing="key", records=[claim, dict(claim, role=None)]), original


def test_one_original_two_assignments():
    result = counts({"records": [joined(*fixture())]})
    assert result["uses"]["uses"] == 2 and result["uses"]["direct"] == 1
    assert result["source"]["section_cfo"] == result["flags"]["syntax_future"] == 1


@pytest.mark.parametrize("change", [dict(question=-1), dict(question=1), dict(status="missing"), dict(location="body"),
                                    dict(direct=False)])
def test_source_drift(change):
    a, b = fixture()
    a["records"][0].update(change)
    with pytest.raises(DataQualityError):
        joined(a, b)


def test_missing_question():
    a, b = fixture()
    a["records"] = []
    with pytest.raises(DataQualityError):
        joined(a, b)
