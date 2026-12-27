"""The PDF check is offline by default and refuses partial archive state."""
import json
from datetime import datetime, timezone

import httpx
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_paired_share_files as pdf


P = "finalpage/2019-01-01/1202222222.PDF"


def test_recorder_rejects_noninventory_urls_and_duplicate_requests(tmp_path):
    hook = pdf.guard(tmp_path, {P})
    good = httpx.Request("GET", pdf.URL + P)
    for changed in (httpx.Request("GET", pdf.URL + P + "?test=1"),
                    httpx.Request("POST", pdf.URL + P), httpx.Request("GET", "https://other.test/" + P)):
        with pytest.raises(DataQualityError, match="Unapproved"):
            hook(changed)
    hook(good)
    with pytest.raises(FileExistsError):
        hook(good)
    with pytest.raises(DataQualityError, match="unfinished"):
        pdf.account(tmp_path, {}, pdf.LIMIT)


def test_archive_file_names_timing_and_total_are_independent_checks(tmp_path):
    pdf.guard(tmp_path, {P})(httpx.Request("GET", pdf.URL + P))
    now = datetime.now(timezone.utc).isoformat()
    papers = {P: ["version", now, 11]}
    folder = tmp_path / "pdf"
    folder.mkdir()
    for name in ("1202222222.pdf", "1202222222.json"):
        (folder / name).touch()
    assert pdf.account(tmp_path, papers, 11)[0] == 11
    with pytest.raises(DataQualityError, match="budget"):
        pdf.account(tmp_path, papers, 10)
    with pytest.raises(DataQualityError, match="dates"):
        pdf.account(tmp_path, {P: ["version", now, pdf.EACH+1]}, pdf.LIMIT)
    file = tmp_path / "attempts" / (pdf.pin(P) + ".json")
    file.write_text(json.dumps(dict(path="unrelated", at=now)))
    with pytest.raises(DataQualityError):
        pdf.account(tmp_path, papers, 11)


def test_changed_assignment_aborts_before_transport(tmp_path):
    with pytest.raises(DataQualityError):
        pdf.acquire(tmp_path, first=False, authorization=("wrong", pdf.REQUESTS, pdf.FIRST))
    with pytest.raises(DataQualityError):
        pdf.initial({})
    assert not list(tmp_path.iterdir())
