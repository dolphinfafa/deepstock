"""Independent accounting, date, document and precision guards for C1 development only."""
from collections import Counter

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_statement_evidence import (
    REVISIONS, TABLE, amount_change, comparison, cutoff_class, evidence_versions, filings,
    issuer_gaps, key_for, latest_comparison, read_revisions, reconcile, revision_audit,
)


def test_dated_page_register():
    data = filings()
    assert len(data) == 739
    assert Counter(r["state"] for r in data.values()) == {"unmarked": 565, "cancelled": 173, "previous": 1}
    assert sum(bool(r["amount_sha256"]) for r in data.values()) == 734
    assert data["001872.SZ", "20171231"]["symbol"] == "000022.SZ"
    assert data["002355.SZ", "20191231"]["amount_sha256"] == ""
    assert sum(r["basis"] == "nine_months" for r in data.values()) == 12


def test_unreviewed_table_and_inconsistent_rows(tmp_path):
    file = tmp_path / TABLE.name
    file.write_bytes(TABLE.read_bytes().replace(b"unmarked", b"cancelled", 1))
    with pytest.raises(DataQualityError):
        filings(file)
    row = filings()["001872.SZ", "20171231"]
    for change in [dict(symbol="001872.SZ"), dict(period="20181231"), dict(publication="20180308"),
                   dict(state="approved"), dict(second_page=row["first_page"]), dict(amount_sha256=""),
                   dict(source=row["source"].replace("https:", "http:")), dict(basis="one_fen_conflict")]:
        with pytest.raises(DataQualityError):
            key_for(dict(row, **change))


def test_earliest_day_is_not_the_latest_value():
    document = dict(publication="20110419", amount_sha256="early")
    versions = {"20130620": ["early"], "20110620": ["revised"]}
    assert comparison(document, versions) == ("document_earlier", "different")
    assert comparison(document, {"20110419": ["early", "other"]}) == ("same", "unresolved_archive")
    assert comparison(document, {"20110418": ["early"]}) == ("document_later", "equal")
    assert comparison(dict(document, amount_sha256=""), versions)[1] == "unresolved_document"
    assert comparison(document, {}) == ("absent", "not_tested")
    assert comparison(None, {}) == ("no_document", "not_tested")


def test_publication_day_is_excluded_and_missing_components_must_jointly_exist():
    doc = {"state": "unmarked", "publication": "20120430", "amount_sha256": "old"}
    assert cutoff_class([doc], "20120430") == "not_earlier"
    assert cutoff_class([doc, None], "20120531") == "no_document"
    assert cutoff_class([doc, dict(doc, state="previous")], "20120531") == "earlier_with_version_warning"
    assert cutoff_class([dict(doc, amount_sha256="")], "20120531") == "insufficient_precision_or_conflict"
    gaps = {"a": {"20120531": ["20111231", "20110331"]}}
    versions = {"a": {"20111231": {}, "20110331": {}}}
    check = reconcile({("a", "20111231"): doc}, gaps, versions)["cutoff_checks"]
    assert check["annual"] == {"earlier_unmarked": 1} and check["joint"] == {"no_document": 1}
    versions["a"]["20111231"] = {"20120530": ["visible"]}
    with pytest.raises(DataQualityError):
        reconcile({}, gaps, versions)


def test_gap_replay_obeys_issuer_lifetime_and_prior_matching_quarter():
    item = dict(ts_code="000005.SZ", list_date="20070101", delist_date="20120701")
    rows = [dict(ts_code=item["ts_code"], f_ann_date=stamp, report_type="1",
                 end_date=period, n_income_attr_p=amount) for stamp, period, amount in
            [("20120410", "20120331", 100), ("20120430", "20111231", 98), ("20120531", "20110331", 20)]]
    check = issuer_gaps(item, rows, ["20120409", "20120430", "20120531", "20120630", "20120701"])
    assert check == {"20120430": ("20111231", "20110331"), "20120531": ("20110331",)}
    extra = [dict(rows[-1], n_income_attr_p=19), dict(rows[-1], f_ann_date="20210502")]
    versions = evidence_versions(rows + extra, {"20110331"})
    assert len(versions["20110331"]["20120531"]) == 2
    assert versions == evidence_versions(list(reversed(rows + extra)), {"20110331"})
    assert set(versions["20110331"]) == {"20120531"}


def test_additional_same_period_files_are_retained_separately(tmp_path):
    first = filings()
    later = read_revisions(first)
    assert len(later) == 185
    assert Counter(amount_change(first[k], r) for k, rows in later.items() for r in rows) == {
        "same": 155, "changed": 54, "unresolved": 1}
    k = "000820.SZ", "20111231"
    assert later[k][0]["publication"] == first[k]["publication"]
    assert latest_comparison(first[k], later[k], "20120430") == "same_day_unordered"
    invalid = tmp_path / REVISIONS.name
    invalid.write_bytes(REVISIONS.read_bytes().replace(b"updated", b"unmarked", 1))
    with pytest.raises(DataQualityError):
        read_revisions(first, invalid)
    with pytest.raises(DataQualityError):
        key_for(later[k][0])


def test_revision_is_invisible_until_after_publication_and_uses_no_order_tiebreaker():
    first = dict(publication="20120425", amount_sha256="old")
    update = dict(publication="20120430", amount_sha256="new")
    late = dict(publication="20120531", amount_sha256="")
    assert latest_comparison(None, [], "20120430") == "missing"
    assert latest_comparison(first, [update], "20120425") == "first_not_earlier"
    assert latest_comparison(first, [late, update], "20120430") == "first_only"
    assert latest_comparison(first, [update, late], "20120531") == "changed"
    assert latest_comparison(first, [late, update], "20120629") == "unresolved"
    assert latest_comparison(first, [update, dict(update, amount_sha256="old")],
                             "20120531") == "same_day_unordered"
    k = "a", "20111231"
    missing = {"a": {"20120430": ["20111231"], "20120531": ["20111231"]}}
    dates = {"a": {"20111231": {"20120430": ["new", "old"]}}}
    r = revision_audit({k: first}, {k: [update, late]}, missing, dates)
    assert r["components_by_cutoff"] == {"first_only": 1, "changed": 1}
    assert r["joint_change"] == {"changed": 1, "other": 1}
    assert r["vs_same_day_archive"] == {"unresolved": 1, "no_same_day_row": 1}
    assert r["different_later_months"] == r["different_later_issuers"] == 1
    assert r["changed_issuers"] == 1
