"""Prevent any source substitution or incomplete earlier cover from changing a dated C1 decision."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_issuer_remainder as partial
from scripts import cn_comparative_variant as replay
from scripts import report_cn_issuer_months as months
from scripts import report_cn_issuer_sources as identity
from scripts.cn_comparative_fields import amounts
from scripts.report_cn_correction_evidence import amount


def test_separate_diagnostic_does_not_admit_a_bad_pdf(tmp_path):
    evidence = dict(partial.FAILED)
    assert partial.review(tmp_path, evidence) == partial.pin(evidence)
    for key, changed in (("status", 403), ("pdf_end", True), ("begin", 9), ("markup", True), ("sha", "a"*64)):
        with pytest.raises(DataQualityError):
            partial.review(tmp_path, dict(evidence, **{key: changed}))
    (tmp_path / "refused.json").write_text("{}", encoding="utf-8")
    with pytest.raises(DataQualityError):
        partial.review(tmp_path, evidence)


def test_partial_budget_cannot_hide_or_extend_original_request(monkeypatch):
    rows = {str(i).zfill(4): [] for i in range(1728)}
    tags = {p: ["b"*64, "date", 1] for p in sorted(rows)[:1374]}
    tags["0000"][-1] = 1507806762 - 1373
    monkeypatch.setattr(partial, "FIRST", partial.pin(tags))
    assert partial.budget(rows, tags) + partial.FAILED["length"] + partial.LIMIT == partial.BUDGET
    for bad in ({}, dict(tags, external=[])):
        with pytest.raises(DataQualityError):
            partial.budget(rows, bad)
    with pytest.raises(DataQualityError):
        partial.selection(rows)
    with pytest.raises(DataQualityError):
        partial.budget(dict(rows, **{partial.REJECTED: []}), tags)


def subject():
    return dict(code="600001", period="20190331", day="20190425", title="unmarked", aliases=1, special=False,
                days=550, absent=0, gaps=[], choices=dict(warnings=[], chosen=[dict(path="earlier")]),
                supports=["earlier"], result="supported",
                evidence=dict(conflicts=[], warnings=[], missing=[], supports=["earlier"], source="both"))


def prior():
    return dict(subject(), absent=25, result="partial_directory", supports=[])


@pytest.mark.parametrize("kind", ["title", "earlier_form", "earlier_name", "denied"])
def test_new_document_cannot_erase_an_old_objection(kind):
    old, new = prior(), subject()
    if kind == "title":
        old["choices"]["warnings"] = [["20181231", "full", 2]]
    elif kind == "earlier_form":
        old["evidence"]["warnings"] = ["earlier"]
    elif kind == "earlier_name":
        old["evidence"]["conflicts"] = ["other"]
    else:
        old["result"] = "conflict"
    result = identity.preserve(old, new)
    assert result["result"] == "earlier_conflict" and not result["supports"] and result["expanded"] == "supported"
    assert new == subject()


def test_incomplete_inventory_remains_in_denominator():
    old, new = prior(), subject()
    new["evidence"]["missing"] = [partial.REJECTED]
    new["choices"]["chosen"].append(dict(path=partial.REJECTED))
    kept = identity.preserve(old, new)
    assert kept["result"] == "rejected_cover" and kept["supports"] == []
    new["evidence"]["missing"] = ["other"]
    with pytest.raises(DataQualityError):
        identity.preserve(old, new)


@pytest.mark.parametrize("bad", [dict(aliases=2), dict(absent=1), dict(day="20190424"), dict(special=True),
                                dict(title="revised"), dict(days=549), dict(gaps=[["20180102", "20180103"]])])
def test_late_warning_or_missing_day_blocks_support(bad):
    with pytest.raises(DataQualityError):
        identity.preserve(prior(), dict(subject(), **bad))


def test_paired_reports_are_a_subset_and_do_not_supply_a_new_figure():
    s, second = subject(), subject()
    second["evidence"]["source"] = "full"
    links = {"first": s, "second": second}
    papers = {k: dict(code=r["code"], period=r["period"], stamp=r["day"], label=r["title"], complete=True,
                      anchors=[], publisher="name_only", native=amounts([]), combined=amounts([]), quarter="interim",
                      scope_blocked=[], signed_blocked=[], warnings=["no_shared_column"]) for k, r in links.items()}
    original = deepcopy(papers)
    results = dict(subjects=links, selection=months.SELECTION, previous=months.RETAINED, fields=months.FIELDS,
                   provider_values_used=False, input_changes=0, holdout_locked=True, strategy_input_approved=False,
                   paired_covers=["first"], supported=2, complete_covers=2, signed=identity.support(papers, links),
                   paired_signed=identity.support(papers, {"first": s}))
    main, both = months.variation(papers, results)
    strict, paired = months.variation(papers, results, paired=True)
    assert paired == {"first"} and both == set(papers) and papers == original
    assert main["second"]["publisher"] == "earlier" and strict["second"] == papers["second"]
    assert all(v["combined"] == amounts([]) and v["warnings"] for v in main.values())
    for bad in (dict(paired_covers=["second"]), dict(paired_covers=["first", "first"]), dict(complete_covers=1),
                dict(provider_values_used=True), dict(holdout_locked=False)):
        with pytest.raises(DataQualityError):
            months.variation(papers, dict(results, **bad))


def history():
    case = dict(history="abc", source="source", group="all_sole", cutoff="20190430", pair="changed",
                reorganization=False, order="same", symbol="600001.SH", roles={}, repeated=[], joint=["unsupported"]*4)
    for k in replay.ROLES:
        role = dict(period="20190331", stamp="20190425", paths=["doc"], state="sole")
        for when in replay.CHOICES:
            role[when] = dict(paths=["doc"], status=["identity"]*4, raw=[amount(50), amount(50)], before="unused")
        case["roles"][k] = role
    return case


@pytest.mark.parametrize("change", ["path", "day", "amount", "lost", "before", "prior_veto", "status"])
def test_an_issuer_only_trial_can_change_no_other_component(change):
    old, new = history(), history()
    item = new["roles"]["annual"]["exact"]
    item["status"] = ["same"]*4
    replay.unchanged(old, new, issuer=True)
    if change == "path":
        item["paths"] = ["replacement"]
    elif change == "day":
        new["roles"]["interim"]["stamp"] = "20190426"
    elif change == "amount":
        item["raw"][1] = amount(51)
    elif change == "lost":
        old["joint"][-1] = "without_before"
    elif change == "before":
        item["before"] = "same"
    elif change == "prior_veto":
        old["roles"]["annual"]["exact"]["status"][-1] = "scope"
    else:
        item["status"] = ["same"] * 4
        with pytest.raises(DataQualityError):
            replay.unchanged(old, new, issuer=False)
        return
    with pytest.raises(DataQualityError):
        replay.unchanged(old, new, issuer=True)


def test_conflict_breakdown_preserves_rejected_case_and_previous_veto():
    record = dict(result="conflict", code="000001", period="20120331", day="20120429", supports=[],
                  choices={"warnings": ["ambiguous"]}, evidence={"conflicts": []})
    records = {"a": record, "b": dict(record, evidence={"conflicts": ["report"]}),
               "c": dict(record, evidence={"conflicts": ["report"]}, choices={"warnings": []}),
               "d": dict(record, result="rejected_cover", expanded="conflict")}
    sample = dict(subjects=records, paired_covers=[], unavailable=["d"])
    details = identity.conflicts(sample)
    assert details["warning"] and not details["conflict"] and details["blocked"][-1] == "conflict"
    assert details["reasons"] == dict(both=1, issuer=1, warning=1)
    assert not details["distinct"]
    records["a"] = dict(record, choices={"warnings": []})
    with pytest.raises(DataQualityError):
        identity.conflicts(sample)
