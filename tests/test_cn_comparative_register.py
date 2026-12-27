"""Full population gates against segment loss, stale pins or a changed release classification."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_comparative_join as join
from scripts import report_cn_comparative_register as source
from scripts import report_cn_comparative_segments as segments


def sample(n=270):
    return {f"file_{i}": ["20160331", "000028", 355] for i in range(n)}


def packet(subset):
    entries, ledger, secondary = {}, {}, {}
    for path, (period, code, _) in subset.items():
        key = source.pin(path)
        ledger[path] = [key, "2026-12-27T02:30:00+00:00", 350]
        entries[path] = dict(source=key, code=code, period=period, proof=source.pin([key]),
                             pages=3, complete=False, common=[], physical=None, errors={"pdfium": [[1, "issue"]]})
        if path == "file_2":
            secondary[path] = dict(outcome="unresolved")
    return dict(host="quantitative", source=source.pin(subset), versions=segments.VERSIONS,
                records=entries, ledger=ledger, secondary=secondary,
                texts=source.pin({k: v["proof"] for k, v in entries.items()}),
                strategy_input_approved=False, holdout_locked=True, returns_examined=False)


@pytest.fixture
def evidence(tmp_path):
    schedule = sample()
    whole = packet(schedule)
    for first, group in segments.pieces(schedule, 0, len(schedule)):
        path = tmp_path / (str(first) + "-" + source.pin(group))
        segments.persist(path, packet(group))
    report = segments.verify(tmp_path, schedule, whole)
    report["reading"] = source.pin(whole)
    return whole, schedule, report, source.pin(report["segments"])


def test_proof_rebuilt_from_independent_register(evidence):
    source.check_segments(*evidence)


@pytest.mark.parametrize("label", ["count", "pages", "compared_to_full", "reading", "quarterly", "errors", "positions"])
def test_content_or_control_cannot_disappear(evidence, label):
    whole, schedule, result, boundaries = evidence
    with pytest.raises(DataQualityError):
        source.check_segments(whole, schedule, dict(result, **{label: None}), boundaries)


def test_ledger_and_secondary_drift_detected_despite_identical_totals(evidence):
    whole, schedule, result, boundaries = evidence
    for field in ("ledger", "secondary"):
        corrupted = deepcopy(whole)
        if field == "ledger":
            corrupted[field]["file_2"][-1] += 1
        else:
            corrupted[field].clear()
        with pytest.raises(DataQualityError):
            source.check_segments(corrupted, schedule, dict(result, reading=source.pin(corrupted)), boundaries)
    with pytest.raises(DataQualityError):
        source.check_segments(whole, schedule, result, "a" * 64)


def test_no_implicit_monthly_result_from_a_partial_archive(tmp_path):
    keys = dict(fields="a" * 64, adjustments="b" * 64, repetition="c" * 64)
    with pytest.raises(DataQualityError):
        source.validated(tmp_path, {"fields": keys["fields"]})
    with pytest.raises(DataQualityError):
        source.validated(tmp_path, dict(keys, repetition="../"))
    with pytest.raises(DataQualityError):
        join.source_only(tmp_path, keys, "b" * 64)
    with pytest.raises(DataQualityError):
        join.agreement([], [])
    with pytest.raises(DataQualityError):
        list(join.subsets([{}], []))


def test_all_subsets_keep_denominator_and_do_not_drop_date_gaps():
    rows, tags = [], []
    for i in range(17432):
        rows.append(dict(group=("all_sole", "versions", "no_exact", "absent")[i % 4],
                         order="after" if i == 0 else "same", reorganization=i < 11))
        tags.append(dict(result="opposite" if i % 3 == 0 else "same_sign"))
    cohorts = dict(join.subsets(rows, tags))
    assert len(cohorts["all"]) == len(cohorts["opposite"]) + len(cohorts["other_sign"]) == 17432
    assert len(cohorts["single"]) + len(cohorts["versions"]) + len(cohorts["date_gaps"]) == 17432
    assert len(cohorts["transition"]) == 11 and len(cohorts["split_day"]) == 1
