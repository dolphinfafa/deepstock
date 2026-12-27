from datetime import datetime, timezone
from hashlib import sha256
from types import SimpleNamespace

import pytest

from deepstock.data.store import DataQualityError, write_json
from scripts import capture_cn_advanced_documents as docs


FIRST = "finalpage/2019-04-25/15100.PDF"
SECOND = "finalpage/2019-04-26/15101.PDF"
SCHEDULE = {FIRST: ["20181231", "000001", 45], SECOND: ["20190331", "000001", 75]}


def test_sealed_scope_and_literal_urls(monkeypatch):
    def check(rows):
        monkeypatch.setitem(docs.DOCUMENTS, "additional", (len(rows), sum(r[-1] for r in rows.values()), docs.pin(rows)))
        docs.verify_claims(rows, "additional")

    check(SCHEDULE)
    with pytest.raises(DataQualityError):
        docs.verify_claims({FIRST: SCHEDULE[FIRST]}, "additional")
    for specimen in (
        {FIRST: ["20181231", "000001", 40961]},
        {FIRST: ["20190630", "000001", 3]},
        {FIRST: ["20181231", "000001", True]},
        {FIRST.replace("2019", "2021"): SCHEDULE[FIRST]},
        {"https://example.invalid/" + FIRST: SCHEDULE[FIRST]},
        {FIRST: SCHEDULE[FIRST], SECOND.replace("15101", "15100"): SCHEDULE[SECOND]},
    ):
        with pytest.raises(DataQualityError):
            check(specimen)


def existing(root, partial):
    file = root / "pdf" / partial.split("/")[-1].lower()
    file.parent.mkdir(parents=True, exist_ok=True)
    content = b"%PDF-1.5\n%%EOF"
    file.write_bytes(content)
    write_json(file.with_suffix(".json"), dict(path=partial, nbytes=len(content), verified=True, status=200,
               received_at=datetime.now(timezone.utc).isoformat(), sha256=sha256(content).hexdigest()))
    return file


def test_resume_reserves_bytes_for_files_after_a_gap(tmp_path, monkeypatch):
    root = tmp_path / docs.FOLDER
    later = existing(root, SECOND)
    budget = later.stat().st_size * 2
    monkeypatch.setattr(docs, "BUDGET", budget)
    monkeypatch.setattr(docs.shutil, "disk_usage", lambda _: SimpleNamespace(free=docs.RESERVE + 2**24))

    def fetch(bound, path, area):
        assert bound.remaining == budget - later.stat().st_size and path == FIRST and area == root
        existing(root, path)
        return docs.resolve(path, [area])

    monkeypatch.setattr(docs, "retrieve", fetch)
    with pytest.raises(DataQualityError, match="Incomplete"):
        docs.acquire(tmp_path, SCHEDULE, None)
    records = docs.acquire(tmp_path, SCHEDULE, object())
    assert docs.acquire(tmp_path, SCHEDULE, None) == records and records.keys() == SCHEDULE.keys()
    later.write_bytes(b"different")
    with pytest.raises(DataQualityError):
        docs.acquire(tmp_path, SCHEDULE, None)


def test_low_space_and_direct_refusal_stop_before_a_new_request(tmp_path, monkeypatch):
    root = tmp_path / docs.FOLDER
    root.mkdir()
    monkeypatch.setattr(docs.shutil, "disk_usage", lambda _: SimpleNamespace(free=docs.RESERVE + 2**22))
    with pytest.raises(DataQualityError, match="free space"):
        docs.acquire(tmp_path, SCHEDULE, object())
    with pytest.raises(DataQualityError, match="Stop"):
        docs.refusal(root, SimpleNamespace(status_code=429))
    assert (root / "refused.json").is_file()
    with pytest.raises(DataQualityError, match="previous refusal"):
        docs.acquire(tmp_path, SCHEDULE, object())
    for scope in ("server", "previous"):
        with pytest.raises(DataQualityError, match="offline"):
            docs.verify(tmp_path, scope, fetch=True)


def test_legacy_timestamp_must_be_aware(tmp_path):
    root = tmp_path / "cn-issuer-evidence-20261225"
    file = existing(root, FIRST)
    path = file.with_suffix(".json")
    row = docs.json.loads(path.read_bytes())
    row["seen"] = row.pop("received_at")
    write_json(path, row)
    assert docs.observation(file, row["sha256"])[1] == row["seen"]
    write_json(path, dict(row, seen="2026-12-24T14:01:44"))
    with pytest.raises(DataQualityError, match="Changed"):
        docs.observation(file, row["sha256"])


def test_tail_allowance_is_limited_to_verified_prefix(monkeypatch):
    assert docs.allowance(SCHEDULE, {}) == docs.BUDGET
    prefix = {f"entry{i:04}": ["digest", "stamp", 1] for i in range(1744)}
    prefix["entry0000"][-1] = 3757790032 - 1743
    schedule = {**dict.fromkeys(prefix), "tail1": None, "tail2": None, "tail3": None}
    assert docs.allowance(schedule, prefix) == docs.BUDGET
    monkeypatch.setitem(docs.DOCUMENTS, "additional", (1747, 0, docs.pin(schedule)))
    with pytest.raises(DataQualityError, match="Changed acquisition"):
        docs.allowance(schedule, prefix)
    monkeypatch.setattr(docs, "PREFIX", docs.pin(prefix))
    assert docs.allowance(schedule, prefix) == 3757790032 + 8 * 2**20
    assert docs.allowance(schedule, dict(prefix, tail1=["more", "later", 11])) == 3757790032 + 8 * 2**20
    prefix["entry0001"][0] = "changed"
    with pytest.raises(DataQualityError, match="Changed acquisition"):
        docs.allowance(schedule, prefix)
