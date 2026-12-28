import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_monthly_warmup_issuers import CLAUSES, SCHEDULE, clause, verify_plan


@pytest.mark.parametrize("index,count", enumerate([2, 1, 8, 35]))
def test_exact_pages_and_dates_in_both_readings(index, count):
    verify_plan()
    name, _, _, pages, _ = SCHEDULE[index]
    text = ["" for _ in range(count)]
    text[0] = name[:6]
    for j in pages:
        text[j-1] += CLAUSES[index] if len(pages) == 1 else (
            CLAUSES[index][:5] if j == 1 else CLAUSES[index][5:])
    layers = {"pdfium": text, "pypdf": text.copy()}
    assert clause(index, layers)["pages"] == count
    layers["pypdf"][pages[-1]-1] += "X"
    with pytest.raises(DataQualityError):
        clause(index, layers)
    layers["pypdf"] = text
    text[0] = text[0].replace(name[:6], "000000")
    with pytest.raises(DataQualityError):
        clause(index, layers)


def test_changed_disclosure_order_is_not_allowed(monkeypatch):
    monkeypatch.setattr("scripts.report_cn_monthly_warmup_issuers.SCHEDULE", SCHEDULE[::-1])
    with pytest.raises(DataQualityError):
        verify_plan()
