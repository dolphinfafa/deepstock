"""Release visibility and reference-level controls with no access to a private archive."""
from copy import deepcopy
from datetime import date

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_comparative_validation as audit
from scripts.cn_release_stream import amount


P, A, C, L = map(amount, [-81000, 56000, 22100, -81100])


def url(when, n=1):
    return "finalpage/" + date.fromisoformat(when).isoformat() + f"/{n}.PDF"


EARLY = url("20150426")
ANNUAL = url("20160309")
RELEASE = url("20160426")


def document(period, stamp, token, comparison=None, before=None, **overrides):
    values = dict(current=token, compared=comparison, before=before, conflicting=False,
                  pair_locations=[1] if comparison else [], before_locations=[1] if before else [])
    paper = dict(label="unmarked", code="600028", stamp=stamp, period=period, publisher="direct", complete=True,
                 warnings=[], native_warnings=[], scope_blocked=[], signed_blocked=[],
                 native=deepcopy(values), combined=values)
    paper.update(overrides)
    return paper


def history(day="20160426", before=P):
    symbol = "600028.SH"
    sources = {
        EARLY: document("20150331", "20150426", P),
        ANNUAL: document("20151231", "20160309", A),
        RELEASE: document("20160331", "20160426", C, L, before),
    }
    if day != "20160426":
        sources[url(day)] = document("20160331", day, C, L, before)
    periods = {}
    for role, path, published, token in (("interim", EARLY, "20150426", P), ("annual", ANNUAL, "20160309", A),
                                        ("current", RELEASE, "20160426", C), ("comparison", url(day), day, L)):
        end = sources[path]["period"]
        timeline = sorted([r["stamp"], name, r["label"]] for name, r in sources.items() if r["period"] == end)
        tag, paths = audit.relative(timeline, published, "20160429")
        periods[role] = [end, published, token, tag, [p[1] for p in paths]]
    pair = audit.pin([symbol, "20150331", "20150426", P, day, L])
    record = [symbol, "20160429", pair, audit.group_state(periods), periods]
    checks = {k: dict(state="shared", common=1) for k, r in sources.items() if r["combined"]["before"]}
    return record, sources, checks, {}


def test_all_four_exact_with_explicit_before():
    row = audit.month(*history())
    assert row["joint"] == ["with_before"] * 4
    assert all(audit.coverage(row, "signed")[k] for k in ("exact", "with_before", "sole", "no_repeat"))
    stats = audit.summary([row], details=True)
    assert stats["months"] == stats["pairs"] == 1
    assert stats["levels"]["signed"]["roles"]["comparison"]["available"] == dict(exact=1, first=1, latest=1)


@pytest.mark.parametrize("target, order", [("20160425", "before"), ("20160427", "after")])
def test_two_individually_supported_dates_cannot_form_one_announcement(target, order):
    row = audit.month(*history(day=target))
    assert row["order"] == order and row["joint"] == ["different_day"] * 4
    assert all(r["exact"]["status"] == ["same"] * 4 for r in row["roles"].values())
    assert not audit.coverage(row, "signed")["exact"]


def test_before_column_missing_mismatched_or_unconfirmed():
    assert audit.month(*history(before=amount(81000)))["joint"] == ["before_differs"] * 4
    assert audit.month(*history(before=None))["joint"] == ["without_before"] * 4
    args = history(before=None)
    args[2][RELEASE] = dict(state="one_reader", common=0)
    assert audit.month(*args)["joint"] == ["before_uncertain"] * 4
    args[2][RELEASE] = dict(state="shared", common=1)
    with pytest.raises(DataQualityError):
        audit.month(*args)
    record, papers, _, repeats = history()
    with pytest.raises(DataQualityError):
        audit.month(record, papers, {}, repeats)


def test_date_or_version_failure_never_selects_an_alternative_signed_match():
    record, papers, before, repeated = history()
    changed = url("20150427")
    papers[changed] = dict(papers.pop(EARLY), stamp="20150427")
    record[4]["interim"][3:] = ["after", [changed]]
    record[3] = "no_exact"
    row = audit.month(record, papers, before, repeated)
    prior = row["roles"]["interim"]
    assert prior["first"]["status"] == prior["latest"]["status"] == ["same"] * 4
    assert prior["exact"]["status"] == ["missing"] * 4
    assert not audit.coverage(row, "combined")["exact"]
    record[4]["interim"][3:] = ["absent", []]
    record[3] = "absent"
    assert audit.month(record, papers, before, repeated)["joint"] == ["unsupported"] * 4


@pytest.mark.parametrize("label", ["cancelled", "revised", "qualified"])
def test_title_and_amount_conflict_are_separate(label):
    record, papers, before, repeated = history()
    papers[ANNUAL]["label"] = label
    papers[ANNUAL]["combined"]["current"] = amount(-56000)
    record[4]["annual"][3] = label
    record[3] = "versions"
    check = audit.month(record, papers, before, repeated)["roles"]["annual"]["exact"]
    assert check["status"] == [label] * 4 and check["raw"] == ["same", "different"]


def test_same_day_tie_keeps_both_copies_even_if_only_one_signed_amount_matches():
    record, papers, before, repeated = history()
    extra = url("20150426", 2)
    papers[extra] = document("20150331", "20150426", amount(81000))
    record[4]["interim"][3:] = ["multiple", [EARLY, extra]]
    record[3] = "versions"
    observed = audit.month(record, papers, before, repeated)
    assert observed["roles"]["interim"]["exact"]["paths"] == [EARLY, extra]
    assert observed["roles"]["interim"]["exact"]["status"] == ["tie"] * 4
    assert observed["joint"] == ["unsupported"] * 4


def test_unique_on_exact_day_keeps_other_visible_years_and_multiple_day_controls():
    record, papers, before, repeated = history()
    extra = url("20160425")
    papers[extra] = document("20151231", "20160425", amount(-56000), label="revised")
    record[4]["annual"][3:] = ["newer", [ANNUAL, extra]]
    record[3] = "versions"
    row = audit.month(record, papers, before, repeated)
    flag = audit.coverage(row, "signed")
    assert flag["exact"] and not flag["sole"]
    assert row["roles"]["annual"]["latest"]["status"] == ["revised"] * 4


def test_missing_and_competing_amounts_and_unverified_names():
    for opts, result in (({"warnings": ["competing_values"]}, "competing_values"),
                         ({"warnings": ["quarter_warning"]}, "quarter_warning"),
                         ({"complete": False}, "incomplete"), ({"publisher": "name_only"}, "identity")):
        args = history()
        args[1][EARLY].update(opts)
        roles = audit.month(*args)["roles"]
        assert roles["interim"]["exact"]["status"] == [result] * 4
    args = history(before=None)
    for k in ("native", "combined"):
        args[1][RELEASE][k].update(compared=None, pair_locations=[])
    assert audit.month(*args)["roles"]["comparison"]["exact"]["status"] == ["missing_comparison"] * 4


def test_sign_scope_and_layout_controls_never_rehabilitate_a_veto():
    args = history()
    args[1][ANNUAL]["signed_blocked"] = [4]
    args[1][EARLY]["native_warnings"] = ["no_shared_column"]
    row = audit.month(*args)
    assert row["joint"] == ["unsupported", "with_before", "with_before", "unsupported"]
    assert row["roles"]["annual"]["exact"]["status"][-1] == "signed_position"
    args[1][ANNUAL]["scope_blocked"] = [4]
    row = audit.month(*args)
    assert row["roles"]["annual"]["exact"]["status"][-2:] == ["scope", "scope"]
    assert row["joint"][-2:] == ["unsupported", "unsupported"]


@pytest.mark.parametrize("zero, levels, strict", [
    (True, ["signed"], True), (False, [], True), (False, ["signed"], False),
])
def test_only_verified_nonzero_prior_repetitions_activate_the_strict_control(zero, levels, strict):
    record, papers, before, repeated = history()
    repeated[RELEASE] = [dict(kind="compared", order="prior", zero=zero, levels=levels, annual=ANNUAL)]
    flags = audit.coverage(audit.month(record, papers, before, repeated), "signed")
    assert flags["no_verified_repeat"] is strict and not flags["no_repeat"] and flags["exact"]


def test_later_annual_is_invisible_on_cutoff_and_never_a_prior_trigger():
    record, papers, before, repeated = history()
    path = url(record[1])
    papers[path] = document("20151231", record[1], L)
    repeated[RELEASE] = [dict(kind="compared", order="later", zero=False, levels=["signed"], annual=path)]
    assert not audit.month(record, papers, before, repeated)["repeated"]
    record[4]["annual"][4].append(path)
    with pytest.raises(DataQualityError):
        audit.month(record, papers, before, repeated)
    record[1] = "20160531"
    record[4]["annual"][3] = "newer"
    record[3] = "versions"
    row = audit.month(record, papers, before, repeated)
    assert row["repeated"] == ["later"] and audit.coverage(row, "signed")["exact"]


@pytest.mark.parametrize("change", ["code", "order", "pair", "period", "date", "tag", "comparative", "duplicate"])
def test_inconsistent_role_history_rejected(change):
    record, papers, before, repeated = history()
    if change == "code":
        papers[EARLY]["code"] = "600029"
    if change == "order":
        record[4]["annual"][1] = "20160503"
    if change == "pair":
        record[2] = "a" * 64
    if change == "period":
        record[4]["comparison"][0] = "20160630"
    if change == "date":
        papers[RELEASE]["stamp"] = "20160425"
    if change == "tag":
        record[4]["current"][3] = "newer"
    if change == "comparative":
        record[4]["comparison"][4] = []
    if change == "duplicate":
        record[4]["interim"][4].append(EARLY)
    with pytest.raises(DataQualityError):
        audit.month(record, papers, before, repeated)


def test_same_pair_can_have_partial_coverage():
    first = audit.month(*history())
    record, papers, before, repeated = history()
    record[1] = "20160531"
    another = url("20160514")
    papers[another] = document("20151231", "20160514", A)
    record[4]["annual"][3:] = ["newer", [ANNUAL, another]]
    record[3] = "versions"
    second = audit.month(record, papers, before, repeated)
    counts = audit.level_stats([first, second], "signed")
    assert counts["pairs"] == counts["mixed_history"] == 1
    assert counts["any_month"]["exact"] == counts["all_months"]["exact"] == 1
    assert counts["mixed_approval"]["sole"] == 1 and counts["all_months"]["sole"] == 0


def test_no_partial_cohort_as_full_and_no_changed_sign_references():
    record, papers, before, repeated = history()
    with pytest.raises(DataQualityError):
        audit.dated_cases([record], papers, before, repeated)
    row = audit.month(record, papers, before, repeated)
    case = dict(issuer=row["symbol"], cutoff=row["cutoff"], pair=row["pair"], state="different", order="same",
                result="opposite", version="a", origin="complete", previous="single_day", annual="single_day",
                current="single_day", on_cutoff=True)
    assert audit.overlay([row], [case])[0]["result"] == "opposite"
    with pytest.raises(DataQualityError):
        audit.overlay([row], [dict(case, order="after")])
    with pytest.raises(DataQualityError):
        audit.overlay([row], [case, case])
