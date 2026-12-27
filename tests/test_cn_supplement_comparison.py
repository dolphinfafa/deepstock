"""Signed September overlaps and alternative directory checks. Synthetic filings only."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_comparative_validation as dated
from scripts import cn_september_links as links
from scripts import cn_supplement_comparison as trial
from scripts import report_cn_supplement_sources as sources
from scripts import report_cn_title_positions as titles
from scripts.cn_comparative_fields import amounts
from scripts.cn_comparative_gaps import ADDITIONS, CANDIDATES, REGISTER
from scripts.cn_release_stream import amount
from scripts.report_cn_supplement_join import summarize

P, A, NOW, COMP = [amount(x) for x in (90346, 7013, -32007, 90344)]
ZERO = amount(0)
FIRST = "finalpage/2015-10-28/11.PDF"
YEAR = "finalpage/2016-03-15/12.PDF"
LATER = "finalpage/2016-10-29/13.PDF"


def example():
    native = dict(common=[], physical=dict(common=[], readers={k: [] for k in links.READERS}),
                  code="600000", status="direct", source=NOW, proof=A, period="20160930",
                  pages=3, complete=True, conflict=[False]*3, **{k: dict(cells=[]) for k in links.READERS})
    checked = dict(publisher="direct", code="600000", period="20160930", stamp="20161029", source=NOW,
                   pages=3, complete=True, label="unmarked", native_warnings=["no_shared_column"],
                   warnings=["no_shared_column"], combined=amounts([]), native=amounts([]), source_record=links.pin(native),
                   scope_blocked=[], signed_blocked=[], legal=ZERO)
    positions = [dict(source=P, name=ZERO, label=[[2, i, 50, 60]], location=[2, i, 50, 60]) for i in range(6, 10)]
    values = dict(amounts=[[ZERO, A, NOW, COMP], [ZERO, A, NOW, COMP], [ZERO]*4], balanced=[True]*4,
                  negative_zero=False)
    evidence = dict(result="additional", headings={k: [[2, "exact", A]] for k in links.READERS},
                    code="600000", period="20160930", status="direct", source=NOW, scale=1,
                    native=A, proof=[[2, NOW]], record=links.pin(native), registered=links.pin(native),
                    trace=dict(positions=positions), previous="missing", cohort="later", grid="matched",
                    issuer=[["valid", 1], ["valid", 1]], findings=values, comparison=links.compare(native, values))
    return native, checked, evidence


def test_agreement_keeps_signed_amount_and_scope_vetoes_distinct():
    native, checked, evidence = example()
    decision = links.assess(evidence, native, native, checked, "later")
    assert decision["pair"] == [NOW, COMP] and decision["address"][:2] == [2, 7]
    old = deepcopy(checked)
    update, cells = trial.append_grid(checked, [], decision)
    assert update["combined"] == amounts(cells) and update["combined"]["compared"] == COMP
    assert checked == old and not update["warnings"] and update["native_warnings"] == ["no_shared_column"]
    assert update["native"] == checked["native"]


@pytest.mark.parametrize("field,value", [
    ("source", ZERO), ("native", ZERO), ("registered", ZERO), ("previous", "current_only"),
    ("proof", [[4, P]]), ("proof", [[2, P], [2, P]]), ("scale", 1000), ("grid", "split"),
    ("cohort", "design"), ("status", "name_only"), ("result", "confirmed"),
    ("issuer", [["valid", 1], ["valid", 1000]]),
])
def test_wrong_attachment_or_acceptance_is_rejected(field, value):
    native, checked, evidence = example()
    evidence[field] = value
    with pytest.raises(DataQualityError):
        links.assess(evidence, native, native, checked, "later")


@pytest.mark.parametrize("reason", ["negative_zero", "unbalanced", "one_side", "tag", "changed_overlap"])
def test_recompute_controls_before_comparison(reason):
    native, checked, evidence = example()
    if reason == "negative_zero":
        evidence["findings"]["negative_zero"] = True
    elif reason == "unbalanced":
        evidence["findings"]["balanced"][1] = False
    elif reason == "one_side":
        evidence["headings"]["pdfium"] = []
    elif reason == "tag":
        evidence["trace"]["positions"][1]["location"][0] = 3
    else:
        evidence["comparison"]["prior_conflict"] = True
    with pytest.raises(DataQualityError):
        links.assess(evidence, native, native, checked, "later")


@pytest.mark.parametrize("veto,key", [
    ({"scope_blocked": [2]}, "position"), ({"signed_blocked": [3]}, "position"),
    ({"label": "revised"}, "version"), ({"publisher": "earlier"}, "issuer"),
    ({"native_warnings": ["competing_values"]}, "warning"), ({"warnings": ["quarter_warning"]}, "warning"),
])
def test_existing_warning_is_never_removed(veto, key):
    native, checked, evidence = example()
    accepted = links.assess(evidence, native, native, checked, "later")
    checked.update(veto)
    result = links.assess(evidence, native, native, checked, "later")
    assert result["status"] == key and result["pair"] is None
    with pytest.raises(DataQualityError):
        trial.append_grid(checked, [], accepted)


def test_one_sided_readings_and_lost_explicit_positions():
    native, checked, evidence = example()
    native["pypdf"]["cells"].append([2, 1, "statement_pair", NOW, P, None])
    assert links.restriction(native, checked, [NOW, COMP]) == "other_amount"
    native["pypdf"]["cells"].clear()
    native["physical"]["readers"]["pdfium"].append([2, 3, "dated_consolidated", COMP, NOW])
    assert links.restriction(native, checked, [NOW, COMP]) == "other_amount"
    old = [["native", 2, "explicit_before_first", NOW, COMP, P]]
    checked["combined"] = amounts(old)
    with pytest.raises(DataQualityError):
        trial.append_grid(checked, old, dict(pair=[NOW, COMP], status="clear", result="additional", address=[2]))


def test_only_new_comparative_uses_the_independent_pair():
    native, checked, evidence = example()
    accepted = links.assess(evidence, native, native, checked, "later")
    symbol = "600000.SH"
    papers = {LATER: checked}
    shared = {LATER: []}
    for p, period, stamp, value in [(FIRST, "20150930", "20151028", P), (YEAR, "20151231", "20160315", A)]:
        shared[p] = [["native", 1, "printed", value, None, None]]
        papers[p] = dict(checked, native=amounts(shared[p]), combined=amounts(shared[p]), period=period, stamp=stamp,
                         warnings=[], native_warnings=[])
    terms = {role: [papers[p]["period"], papers[p]["stamp"], value, "sole", [p]] for role, p, value in [
        ("interim", FIRST, P), ("annual", YEAR, A), ("current", LATER, NOW), ("comparison", LATER, COMP)]}
    identifier = links.pin([symbol, *terms["interim"][:3], *terms["comparison"][1:3]])
    case = [symbol, "20161031", identifier, "all_sole", terms]
    old = dated.month(case, papers, {}, {})
    assert old["joint"] == ["unsupported"] * 4
    original = dict(records=papers)
    extra = dict(fields=links.pin(original), records={LATER: accepted}, provider_values_used=False, input_changes=0)
    work, changed, matches = trial.variations(original, shared, extra, {}, "september")
    later, checks = trial.simulate([old], [case], {}, work, {}, matches, changed)
    assert later[0]["joint"] == ["unsupported"] + ["without_before"] * 3
    assert not papers[LATER]["combined"]["current"]
    assert trial.difference([old], later)["changes"] == {"gained": 1}
    assert trial.difference(later, [old])["changes"] == {"lost": 1}
    assert summarize(checks)["uses"] == 2
    assert summarize(checks)["roles"]["comparison"] == {"same": 1}
    changed_annual = deepcopy(later[0])
    changed_annual["roles"]["annual"]["exact"]["status"][-1] = "different"
    with pytest.raises(DataQualityError):
        trial.delta(old, changed_annual, changed)


def receipts():
    ledger = {p: [P, "2026-12-27T00:00:00+00:00", 500] for p in ADDITIONS}
    rows = {p: dict(code=t[1], period=t[0], source=P, complete=False, physical=None, proof=A)
            for p, t in ADDITIONS.items()}
    return dict(records=rows, secondary={}, ledger=ledger, host="quantitative", versions=titles.VERSIONS,
                source=links.pin(ADDITIONS), texts=links.pin({p: A for p in rows}), missing=REGISTER,
                previous=dict(additional=COMP, large=links.HELD_SOURCES["large"][1]), candidates=CANDIDATES,
                strategy_input_approved=False, returns_examined=False, holdout_locked=True)


def test_supplemental_identity_and_date_checks():
    data = receipts()
    names = {p: [v[1], v[0], p[10:20].replace("-", ""), "unmarked", v[2]] for p, v in ADDITIONS.items()}
    sources.dates(names, data)
    assert len(titles.approved(data, links.pin(data["ledger"]), COMP)) == 4
    with pytest.raises(DataQualityError):
        titles.approved(data, links.pin(data["ledger"]), NOW)
    with pytest.raises(DataQualityError):
        titles.approved(data, P, COMP)
    key = next(iter(ADDITIONS))
    data["ledger"][key][1] = "2012-01-01T00:00:00"
    with pytest.raises(DataQualityError):
        sources.dates(names, data)
    names[key][2] = "20110301"
    with pytest.raises(DataQualityError):
        sources.dates(names, receipts())


def test_registers_are_never_combined():
    with pytest.raises(DataQualityError):
        sources.report(None, NOW, fields=A, archive=COMP)
    with pytest.raises(DataQualityError):
        sources.report(None, NOW, archive=COMP)
