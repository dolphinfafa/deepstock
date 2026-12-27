"""Check C1 date, role, issuer and separate support accounting using synthetic positions only."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_comparative_index as index
from scripts import report_cn_comparative_index as report


def month(issues=None, before="not_seen", *, ordered=True):
    papers, roles = {}, {}
    for k in index.ROLES:
        name = "current" if k == "comparison" and ordered else k
        error = (issues or {}).get(k, "same")
        exact = [] if error == "missing" else ([name, "two"] if error == "tie" else [name])
        for key in exact:
            papers[key] = dict(period="20190930", stamp="20191031", warnings=[], publisher="direct",
                               label="unmarked", complete=True, scope_blocked=False, signed_blocked=False)
        test = dict(paths=exact, status=[error] * 4, raw=["same", "different" if error == "different" else "same"],
                    before="unavailable" if len(exact) != 1 else (before if k == "comparison" else "unused"))
        roles[k] = dict(exact=test, state="sole", stamp="20191031", period="20190930", paths=exact[:])
    direction = "same" if ordered else "before"
    state = index.supported(roles, -1, direction)
    row = dict(roles=roles, symbol="600000.SH", cutoff="20191129", order=direction, group="all_sole",
               joint=[state] * 4, pair="pair", reorganization=False)
    return row, papers


def revision(row, status="without_before", positions=("annual",), group="all_sole"):
    key = row["symbol"], row["cutoff"]
    affected = {k: dict(path=row["roles"][k]["exact"]["paths"][0], result="same") for k in positions}
    return {key: dict(status=status, group=group, affected=affected)}


def catalogue(row, papers, **variants):
    return index.catalogue(row, dict(source="other", result="same_sign"), papers, variants)


@pytest.mark.parametrize("before,original,state", [
    ("same", "with_before", "original"), ("not_seen", "without_before", "original"),
    ("different", "before_differs", "open"), ("unconfirmed", "before_uncertain", "open"),
])
def test_only_a_confirmed_or_unseen_before_can_clear_the_controls(before, original, state):
    row, papers = month(before=before)
    entry = catalogue(row, papers)
    assert entry["state"] == state and entry["original"] == original
    assert entry["with_before"] == (before == "same")
    if state == "open":
        assert entry["blocked"] == ["comparison"]
        assert index.single_cause(entry, papers) == "before_" + before


def test_only_one_key_even_for_three_positive_replays():
    row, papers = month({"annual": "identity"})
    changed = revision(row)
    entry = catalogue(row, papers, extended_issuer=changed, paired_issuer=changed, income_positions=changed)
    data = index.status([entry])
    assert data["states"]["individual"]["months"] == data["demonstrated"]["months"] == 1
    assert sum(data["variants"].values()) == 3
    assert len(data["overlapping_months"]) == 3
    assert data["states"]["original"]["months"] == data["states"]["open"]["months"] == 0
    with pytest.raises(DataQualityError):
        index.status([entry, entry])


def test_original_never_becomes_a_gain_and_never_disappears():
    row, papers = month()
    item = catalogue(row, papers, unit_positions=revision(row))
    assert item["state"] == "original" and not item["gained"]
    with pytest.raises(DataQualityError):
        catalogue(row, papers, unit_positions=revision(row, status="unsupported"))


def test_sole_with_explicit_before_must_be_the_same_demonstration():
    row, papers = month({"annual": "no_shared_column"})
    item = catalogue(row, papers, september=revision(row), income_positions=revision(
        row, status="with_before", group="versions"))
    assert item["sole"] and item["with_before"] and not item["sole_before"]
    assert index.status([item])["multiple_types_of_support"] == 1


def test_two_partial_independent_readings_do_not_fill_a_month():
    row, papers = month({"annual": "identity", "interim": "no_shared_column"})
    one = revision(row, status="unsupported")
    two = revision(row, positions=("interim",), status="unsupported")
    entry = catalogue(row, papers, extended_issuer=one, income_positions=two)
    assert entry["state"] == "open" and not entry["gained"]
    assert index.classify(entry) == "several_documents"
    with pytest.raises(DataQualityError):
        catalogue(row, papers, extended_issuer=revision(row), income_positions=two)


@pytest.mark.parametrize("variant", ["paired_issuer", "unregistered"])
def test_unknown_or_impossible_standalone_variant(variant):
    r, papers = month({"annual": "identity"})
    with pytest.raises(DataQualityError):
        catalogue(r, papers, **{variant: revision(r)})


@pytest.mark.parametrize("bad,reason", [
    ({"annual": "missing"}, "missing_day"), ({"annual": "tie"}, "multiple_candidates"),
    ({"current": "identity", "comparison": "identity"}, "one_document"),
    ({"interim": "different"}, "one_role"), ({"comparison": "missing_comparison"}, "one_role"),
    ({"interim": "cancelled", "annual": "revised"}, "several_documents"),
])
def test_physical_role_classes(bad, reason):
    row, papers = month(bad)
    entry = catalogue(row, papers)
    assert index.classify(entry) == reason
    info = index.diagnostics([entry], papers)
    assert info["classes"] == {reason: 1}
    assert info["affected_files"] == len({p for k in bad for p in row["roles"][k]["paths"]})
    assert info["absent_days"] == int(reason == "missing_day")
    assert info["tied_days"] == int(reason == "multiple_candidates")
    assert sum(v["uses"] for v in info["roles"].values()) == len(bad)


def test_earlier_validation_can_hide_identity_and_sign_constraints():
    r, papers = month({"annual": "identity"})
    papers["annual"].update(publisher="uncertain_name", signed_blocked=True, warnings=["no_shared_column"])
    entry = catalogue(r, papers)
    assert index.single_cause(entry, papers) == "identity+no_shared_column+signed_position"
    stats = index.diagnostics([entry], papers)
    assert stats["one_file_detail"]["groups"]["multiple"]["months"] == 1
    assert stats["publishers"] == {"uncertain_name": 1} and stats["signed"] == 1


def test_split_day_overrides_a_four_role_value_match():
    r, papers = month(ordered=False)
    entry = catalogue(r, papers)
    assert index.classify(entry) == "split_day" and not entry["blocked"]
    assert index.diagnostics([entry], papers)["patterns"] == {"clock": 1}
    with pytest.raises(DataQualityError):
        catalogue(r, papers, extended_issuer=revision(r))


@pytest.mark.parametrize("alter", ["different_stamp", "different_period", "hidden_exact", "altered_joint", "duplicate"])
def test_different_role_reference(alter):
    row, papers = month()
    if alter == "different_stamp":
        papers["current"]["stamp"] = "20191101"
    elif alter == "different_period":
        papers["annual"]["period"] = "20181231"
    elif alter == "hidden_exact":
        row["roles"]["annual"]["paths"] = []
    elif alter == "duplicate":
        row["roles"]["annual"]["exact"]["paths"] *= 2
    else:
        row["joint"][-1] = "unsupported"
    with pytest.raises(DataQualityError):
        catalogue(row, papers)


def test_target_must_supply_the_original_role():
    r, papers = month({"annual": "identity"})
    variant = revision(r)
    next(iter(variant.values()))["affected"]["annual"]["path"] = "current"
    with pytest.raises(DataQualityError):
        catalogue(r, papers, extended_issuer=variant)


def test_lookup_filters_all_unrelated_references():
    r, papers = month({"annual": "no_shared_column"})
    record = catalogue(r, papers, september=revision(r))
    data = dict(records=[record], documents=dict(papers, unrelated="ignore"))
    result = report.find(data, r["symbol"], r["cutoff"])
    assert result["documents"] == papers and "september" not in result["unaltered"]
    assert not result["strategy_input_approved"] and not result["combined_supplements"]
    copy = deepcopy(data)
    del copy["documents"]["annual"]
    with pytest.raises(DataQualityError):
        report.find(copy, r["symbol"], r["cutoff"])


@pytest.mark.parametrize("symbol,cut", [
    ("600000", "20191129"), ("600000.SH", "20201131"), ("600000.SH", "20201231"),
    ("600000.SH", "20191128"), ("600000.SZ", "20191129"), ("600000.SH", "2019-11-29"),
])
def test_only_registered_dates_and_symbols(symbol, cut):
    r, papers = month()
    with pytest.raises(DataQualityError):
        report.find(dict(records=[catalogue(r, papers)], documents=papers), symbol, cut)


@pytest.mark.parametrize("key,save", [(None, False), ("../data", False), ("a" * 64, False), (report.REGISTER, True)])
def test_lookup_cannot_save_or_use_another_file(tmp_path, key, save):
    with pytest.raises(DataQualityError):
        report.report(tmp_path, symbol="600000.SH", cutoff="20191129", index=key, save=save)
    assert not list(tmp_path.iterdir())
