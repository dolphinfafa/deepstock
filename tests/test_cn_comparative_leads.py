"""The exact-day attachment set cannot expand to another issuer, date or location."""
from copy import deepcopy
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_comparative_leads as audit


PATH = "finalpage/2016-04-30/1202284455.PDF"


def case():
    return ["600145", "20160430", 354, "report_revised", "f" * 64,
            [[202, "20160331", "comparison"], [203, "20160331", "comparison"], [204, "20160331", "comparison"]]]


def test_counts_and_bytes_reconcile_without_collapsing_component_uses():
    audit.validate(PATH, case())
    assert sum(v[0] for v in audit.AREAS.values()) == 228
    assert sum(v[1] for v in audit.AREAS.values()) == 992339
    assert len(audit.PREVIOUS) == 5 and PATH not in audit.PREVIOUS
    assert set(audit.OLD) == {"server", "previous"}
    assert "other" not in audit.LABELS and "board_metadata" not in audit.LABELS


@pytest.mark.parametrize("bad", ["finalpage/2021-04-30/1202284455.PDF", PATH + "?download=1", PATH + ".js",
                                  PATH.replace("04-30", "04-28"), "https://example.org/" + PATH])
def test_no_changed_input_or_link(bad):
    with pytest.raises(DataQualityError):
        audit.validate(bad, case())


@pytest.mark.parametrize("field,bad", [
    (0, "60014"), (1, "20160428"), (2, True), (2, -1), (2, 82845), (3, "periodic"), (3, "conditional"),
    (4, "0" * 62), (5, []), (5, [[427, "20160331", "comparison"]]), (5, [[1, "20160630", "interim"]]),
    (5, [[1, "20160330", "interim"]]), (5, [[1, "20160331", "interim"], [1, "20160331", "current"]]),
    (5, [[1, "20160331", "opening"]]),
])
def test_no_other_uses_or_metadata(field, bad):
    entry = case()
    entry[field] = bad
    with pytest.raises(DataQualityError):
        audit.validate(PATH, entry)


def synthetic(monkeypatch, root):
    rows = {PATH: case()}
    monkeypatch.setitem(audit.AREAS, "additional", (1, 354, audit.pin(rows)))
    audit.freeze(root, "additional", rows)
    return rows


def test_read_only_replay_validates_order_and_prior_archive(monkeypatch, tmp_path):
    data = synthetic(monkeypatch, tmp_path)
    before = (tmp_path / "additional.json").read_bytes()
    audit.freeze(tmp_path, "additional", data)
    assert audit.allowance(data, {}) == audit.BUDGET
    with pytest.raises(DataQualityError):
        audit.allowance(data, {"other": []})
    moved = deepcopy(data)
    moved[PATH][5].reverse()
    with pytest.raises(DataQualityError):
        audit.freeze(tmp_path, "additional", moved)
    assert before == (tmp_path / "additional.json").read_bytes()


def test_corrupt_prior_copy_is_rejected_without_repair(monkeypatch, tmp_path):
    rows = synthetic(monkeypatch, tmp_path)
    file = tmp_path / "additional.json"
    file.write_text("{}", encoding="ascii")
    with pytest.raises(DataQualityError):
        audit.freeze(tmp_path, "additional", rows)
    assert json.loads(file.read_bytes()) == {}


@pytest.mark.parametrize("scope", ["previous", "server", "unregistered"])
def test_held_locations_are_never_requested(tmp_path, scope):
    with pytest.raises(DataQualityError):
        audit.ledger(tmp_path, scope, fetch=True)


def test_refusal_and_prior_archives_block_further_requests(monkeypatch, tmp_path):
    root = tmp_path / audit.ROOT / audit.FOLDER_NAME
    synthetic(monkeypatch, root)
    monkeypatch.setattr(audit.shutil, "disk_usage", lambda _: type("Enough", (), {"free": 80 * 2**30}))
    monkeypatch.setattr(audit, "fixed_ledger", lambda *args, **kwargs: pytest.fail("Unexpected transfer"))
    stop = root.parent / "refused.json"
    stop.write_text("{}", encoding="ascii")
    with pytest.raises(DataQualityError):
        audit.ledger(tmp_path, "additional", fetch=True)
    stop.unlink()
    previous = tmp_path / "cn-legacy" / "segment" / "pdf"
    previous.mkdir(parents=True)
    (previous / "1202284455.pdf").write_bytes(b"old")
    with pytest.raises(DataQualityError):
        audit.ledger(tmp_path, "additional", fetch=True)


def test_partial_inventory_cannot_bypass_reserve(monkeypatch, tmp_path):
    root = tmp_path / audit.ROOT / audit.FOLDER_NAME
    synthetic(monkeypatch, root)
    monkeypatch.setattr(audit.shutil, "disk_usage", lambda _: type("Low", (), {"free": 12 * 2**30}))
    with pytest.raises(DataQualityError):
        audit.ledger(tmp_path, "additional", fetch=True)
