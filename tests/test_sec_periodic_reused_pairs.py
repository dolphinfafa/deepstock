import pytest

from deepstock.data.store import DataQualityError

from scripts import report_sec_periodic_reused_pairs as study


def item(year, issuer="single", *, full=True):
    row = dict(cik=7, period=str(year)+"-12-31", form="10-K", filed=str(year+1)+"-02-01",
               accepted=str(year+1)+"-02-01T12:00:00+00:00", url="doc"+str(year))
    section = dict(form="10-K", identity=issuer, mdna={"status": "long", "words": 311},
                   risk={"status": "long", "words": 220})
    links = dict(mdna={"status": "both"}, risk={"status": "both" if full else "start"})
    facts = dict(year=year, days=365, quarter="FY", calendar_difference=0, status="common")
    return row, (dict(input=study.pin(row)), section, links, facts)


def test_originals_both_risk_and_navigation():
    a, x = item(2023)
    b, y = item(2022)
    assert study.review(a, b, x, y)["both"]
    with pytest.raises(DataQualityError):
        study.review(a, b, y, x)
    b, y = item(2022, full=False)
    result = study.review(a, b, x, y)
    assert result["same"] and result["mdna"] and not result["risk"] and not result["both"]


@pytest.mark.parametrize("reason", ["multiple_registrants", "issuer_mismatch", "period_mismatch"])
def test_no_joint_use_of_unconfirmed_ownership(reason):
    a, x = item(2023)
    b, y = item(2022, reason)
    out = study.review(a, b, x, y)
    assert out["details"]["status"] == "matched" and not any(out[k] for k in ("same", "mdna", "risk", "both"))


def test_no_silent_correction_to_a_different_fiscal_step():
    a, x = item(2023)
    b, y = item(2022)
    y[-1]["year"] = 2023
    result = study.review(a, b, x, y)
    assert result["details"]["status"] == "conflict" and not result["same"] and not result["both"]
    y[-1]["status"] = "missing"
    assert study.review(a, b, x, y)["details"]["status"] == "unresolved"


def test_no_receipt_outside_original_folders():
    with pytest.raises(DataQualityError):
        study.original({}, dict(source="other", local_by_cutoff=False), {})


def test_partial_preserves_side():
    part = dict(held="only_earlier", earlier=dict(identity="single", status="common"))
    result = study.profile([part])
    assert result["partial"] == result["documents"] == 1 and result["paired"] == 0
