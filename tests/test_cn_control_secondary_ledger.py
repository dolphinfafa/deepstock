"""Issuer identity, reproducible public HTML and change chronology."""
from hashlib import sha256

import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_control_secondary_ledger as ledger


def rows():
    days = list(reversed(ledger.DATES))
    groups = [days[:5], days[5:] + ["20130601", "20121231", "20111231"]]
    result = []
    for group in groups:
        block = [[k] for k in ledger.LABELS]
        for day in group:
            published, description = ledger.DATES.get(day, (day, "n/a"))
            for row, field in zip(block, [day, published, "", description, "20.0\u4e07\u80a1", "",
                                          "12.000\u4e07\u80a1", "2.000\u4e07\u80a1", "6.000\u4e07\u80a1"], strict=True):
                row.append(field)
        result.extend(block)
    return result


def test_seven_rows_and_all_rounding_positions():
    data = ledger.entries(rows())
    assert list(data) == list(reversed(ledger.DATES))
    assert data["20140311"]["published"] == "20140307"
    assert all(r["balanced"] and len(r["opened"]) == 11 for r in data.values())


@pytest.mark.parametrize("at,k,bad", [(0, 3, "20140912"), (1, 5, "20140401"), (4, 2, "23.0\u4e07\u80a1"),
                                        (7, 1, "2.00\u4e07\u80a1"), (8, 0, "wrong")])
def test_bad_precision_issuance_clock_or_label(at, k, bad):
    raw = rows()
    raw[at][k] = bad
    with pytest.raises(DataQualityError):
        ledger.entries(raw)


def test_parser_and_changed_receipt(tmp_path):
    parser = ledger.Rows()
    parser.feed("<table><tr><td>a <b>b</b></td><td>&nbsp;</td></tr></table>")
    assert parser.rows == [["ab", ""]]
    folder = tmp_path / ledger.ROOT / "source"
    folder.mkdir(parents=True)
    key = sha256(b"abc").hexdigest()
    ledger.write(folder / "attempt.json", dict(started=ledger.now(), url=ledger.URL))
    ledger.write(folder / "response.json", dict(at=ledger.now(), digest=key, size=3, mime="text/html", code=200))
    path = folder / (key+".html")
    path.write_bytes(b"abc")
    assert ledger.reopen(tmp_path)[0] == b"abc"
    path.write_bytes(b"new")
    with pytest.raises(DataQualityError):
        ledger.reopen(tmp_path)
    with pytest.raises(DataQualityError):
        ledger.archive(tmp_path, authorization=(ledger.URL, ledger.LOW, ledger.HIGH, ledger.LIMIT))
    with pytest.raises(DataQualityError):
        ledger.archive(tmp_path, authorization=None, url="https://example.org/")
