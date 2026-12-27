"""Verify traceability of original fiscal evidence and prevent double counting of shared sources."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_preceding_covers as covers
from scripts import cn_preceding_identity as directory
from scripts import report_cn_preceding_comparison as check
from scripts import report_cn_preceding_names as names

FILE = "finalpage/2019-08-28/123.PDF"
OTHER = "finalpage/2019-04-26/124.PDF"
PAPER = dict(period="20190630", code="000001", stamp="20190828", status="name_only", label="unmarked",
             pages=[1, 42], warnings=["quarter_warning"], digest="c" * 64, layouts=["income"], anchors=[])
DECISION = dict(title="unmarked", code="000001", fiscal="20190630", day="20190828", supports=[OTHER])
EXISTING = dict(code="000001", period="20181231", day="20190426", path=OTHER, role="summary", kb=100)


def test_retained_reports_cannot_trigger_new_downloads(tmp_path):
    for choice in ("server", "previous"):
        with pytest.raises(DataQualityError, match="retained"):
            covers.ledger(tmp_path, choice, fetch=True)
    with pytest.raises(DataQualityError):
        covers.provision({OTHER: ["20181231", "000001", 100]}, {})


def test_directory_sharing_requires_identical_scope_and_roles(monkeypatch):
    selected = {OTHER: dict(EXISTING)}
    inventory = {OTHER: ["20181231", "000001", 100]}
    monkeypatch.setitem(names.INVENTORY, "shared", (1, 100, names.pin(inventory)))
    source = {OTHER: dict(valid=True)}
    assert names.overlap(selected, source, deepcopy(selected)) == source
    with pytest.raises(DataQualityError, match="shared"):
        names.overlap(selected, source, {OTHER: dict(EXISTING, role="full")})
    with pytest.raises(DataQualityError):
        names.overlap(selected, {}, selected)


def test_no_download_of_unheld_full_or_use_of_an_unknown_original(tmp_path, monkeypatch):
    monkeypatch.setattr(directory, "existing", lambda _: ({}, {}, {}))
    rows = {OTHER: dict(EXISTING), FILE: dict(EXISTING, role="full", path=FILE)}
    inventory, observed = directory.locate(tmp_path, rows, [])
    assert not observed and set(inventory["unheld"]) == {FILE} and set(inventory["additional"]) == {OTHER}
    monkeypatch.setattr(directory, "existing", lambda _: ({OTHER: ["a" * 64, "time", 9]}, {}, {}))
    inventory, observed = directory.locate(tmp_path, rows, [])
    assert set(inventory["previous"]) == set(observed) == {OTHER} and not inventory["additional"]


def test_competing_names_are_vetoes_not_support_and_leave_the_old_inventories_unchanged():
    identity = dict(legal="abc", printed="absent", original="exact", corrected="exact")
    record = dict(name="abc", code="000001", period="20190630", complete=True, status="name_only",
                  pypdf=dict(identity=identity), pdfium=dict(identity=identity))
    people = {FILE: dict(code="000001", name="abc", period="20190630", organization="A")}
    original = {"abc": {("000002", "B")}}
    named, aliases = names.extend(original, {"000001": "A"}, people, {FILE: record}, {}, {})
    assert aliases == {"abc": {("000002", "B"), ("000001", "A")}} and named[FILE]["complete"]
    assert original == {"abc": {("000002", "B")}}
    with pytest.raises(DataQualityError):
        names.extend(original, {"000001": "A"}, people, {FILE: dict(record, status="direct")}, {}, {})


def test_preserve_shared_decision_and_all_amount_warnings_when_a_prior_cover_passes():
    shared = {OTHER: dict(PAPER, code="000002")}
    direct = dict(shared, **{FILE: PAPER})
    result = check.adjusted(direct, {FILE: {}}, shared, {FILE: DECISION})
    assert result[OTHER] == shared[OTHER]
    assert result[FILE] == dict(PAPER, status="earlier", anchors=[OTHER])
    assert direct[FILE]["status"] == "name_only"
    with pytest.raises(DataQualityError):
        check.adjusted(direct, {FILE: {}}, {}, {FILE: DECISION})
    with pytest.raises(DataQualityError):
        check.adjusted(direct, {FILE: {}, OTHER: {}}, shared, {FILE: DECISION})
    with pytest.raises(DataQualityError):
        check.adjusted(direct, {FILE: {}}, shared, {FILE: dict(DECISION, day="20190829")})


def test_cross_role_and_common_identity_are_linked_even_without_a_common_filings_path():
    base = dict(issuer="000001.SZ", cutoff="20190930", version="v")
    first = dict(base, roles={"current": {"exact": {"paths": [OTHER]}}})
    later = dict(base, roles={"current": {"exact": {"paths": [FILE]}}})
    case = dict(base, unmarked=[True, True], paths=[])
    left = {OTHER: {"anchors": ["shared"]}}
    right = {FILE: {"anchors": [OTHER, "shared"]}}
    seen = check.dependence([case], [first], [later], left, right)
    assert seen["both"] == seen["common_identity"] == seen["cross_role"] == 1
    assert not seen["no_common_path"] and not seen["common_original"]
    with pytest.raises(DataQualityError, match="references"):
        check.dependence([dict(case, paths=[FILE])], [first], [later], left, right)
    with pytest.raises(DataQualityError, match="transition"):
        check.dependence([case], [first], [dict(later, issuer="000002.SZ")], left, right)


def test_trace_rejects_future_publications_and_hides_value_fingerprints():
    record = dict(cutoff="20190930", roles={"current": {"visible": [["20190828", FILE, "unmarked"]]}})
    archive = {FILE: dict(PAPER, value="hidden", anchors=[OTHER])}
    identity = dict(records={FILE: DECISION}, covers={OTHER: {"valid": True}})
    result = check.trace(record, archive, identity, {}, {FILE})
    assert result[FILE]["identity"] == identity["covers"] and "value" not in result[FILE]["source"]
    with pytest.raises(DataQualityError):
        check.trace(dict(record, cutoff="20190828"), archive, identity, {}, {FILE})
    with pytest.raises(DataQualityError):
        check.trace(record, {FILE: dict(PAPER, anchors=[FILE])}, identity, {}, {FILE})
