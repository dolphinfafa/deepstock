"""Synthetic checks for other exhibits on the same accession."""
from hashlib import sha256
import gzip
import json

import pytest

from scripts import report_sec_other_exhibits as alt


def cell(v, end="2023-12-31", kind="diluted", form="10-K"):
    return dict(kind=kind, signed=v, form=form, end=end)


@pytest.mark.parametrize("selected, other, expected", [
    ([], [], "neither"), ([cell("0.02")], [], "selected_only"),
    ([], [[cell("1.00")]], "other_single"),
    ([], [[cell("-1.00")], [cell("-1.0")]], "other_repeated"),
    ([], [[cell("1.00")], [cell("-1.00")]], "other_conflict"),
    ([cell("-1")], [[cell("1")]], "conflict"),
    ([cell("1.00")], [[cell("1.0"), cell("-1", kind="basic")]], "both_same"),
    ([], [[cell("1", form="10-Q"), cell("2", end="2022-12-31")]], "neither"),
])
def test_same_period_all_documents_no_substitution(selected, other, expected):
    got = alt.disagreement(selected, other, "diluted", "10-K", "2023-12-31")
    assert got == expected


def test_preserve_wording_and_repeated_documents_separately():
    def report(i, original, key, wording=""):
        return dict(index=i, html_sha256=key, words_sha256="text", original=original, named_link=True,
                    counted={}, form=None, cells=[], phrases=wording)
    events = [
        dict(reports=[report(1, True, "a", "raise"), report(1, False, "b", "lower")],
             form=None, cik=9, joint={}),
        dict(reports=[report(2, True, "a"), report(2, False, "a", "reiterate")],
             form=None, cik=9, joint={}),
    ]
    result = alt.population(events)
    assert result["events"] == 2 and result["issuers"] == 1 and result["total_other"] == 2
    assert result["wording_only_in_other"] == result["repeated_html"] == 1
    assert result["repeated_text"] == result["other_wording"] == 2


def test_attachments_require_unique_identity_hash_and_clock(tmp_path):
    for folder in ("receipts", "extra", "raw"):
        (tmp_path / folder).mkdir()
    acc = "0000000000-24-000001"
    event = dict(cik=123, accession=acc, acceptance_at="2024-01-12T13:00:00+00:00")
    name = "release.htm"
    path = alt.document_url(event["cik"], acc, name)
    obj = dict(observed_at="2024-01-12T13:00:01+00:00", body="<html>Original</html>", url=path, http_status=200)
    raw = json.dumps(obj).encode()
    key = sha256(raw).hexdigest()
    save = tmp_path / "raw" / (key + ".json.gz")
    save.write_bytes(gzip.compress(raw))
    at = tmp_path / "receipts" / (acc + ".json")
    at.write_text(json.dumps(dict(primary="other", exhibits={name: key})))
    assert alt.files(tmp_path, acc)[1] == {name: key}
    assert alt.body(tmp_path, event, name, key)[1] == "Original"
    (tmp_path / "extra" / at.name).write_text(json.dumps({name: key}))
    for action in (lambda: alt.files(tmp_path, acc), lambda: alt.body(tmp_path, event, "bad.htm", key),
                   lambda: alt.body(tmp_path, dict(event, acceptance_at=obj["observed_at"]), name, key)):
        with pytest.raises(ValueError):
            action()
    save.write_bytes(gzip.compress(raw + b" "))
    with pytest.raises(ValueError):
        alt.body(tmp_path, event, name, key)


def test_link_names_are_only_a_filename_check():
    assert alt.href_names('<html><a href="../A%20B.htm?test">One</a><a href="b.htm#x">Two</a></html>') == {
        "A B.htm", "b.htm"}
