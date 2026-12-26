"""Only authenticated action dates and announcements on precisely the original issuer are admissible here."""
from datetime import date

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_band_announcements as capture
from scripts import cn_band_announcements as titles


def entry(code="000523", stamp="20130812", state="dated", index="62112345"):
    day = date.fromisoformat(stamp).isoformat()
    return [code, "finalpage/" + day + "/" + index + ".PDF", "test", 0, 123, "agency", stamp, state]


def test_two_generic_amendments_and_primary_issuance():
    name = "20130819-000523"
    main = entry()
    more = entry(index="62111111")
    more[2] = "\u4e34\u65f6\u516c\u544a"
    doc = entry(index="62111112")
    selected = titles.related({name: [more, doc]}, {name: [main]})
    assert set(selected) == {main[1], more[1]}
    assert capture.valid(main[1], selected[main[1]], "pdf") == "62112345"
    with pytest.raises(DataQualityError):
        titles.related({name: [more]}, {name: [more]})


@pytest.mark.parametrize("change", [dict(code="000524"), dict(stamp="20130820"), dict(state="conflict")])
def test_cannot_move_issuer_or_dates(change):
    with pytest.raises(DataQualityError):
        titles.related({}, {"20130819-000523": [entry(**change)]})


def test_originals_only(tmp_path):
    with pytest.raises(FileNotFoundError):
        capture.collect(tmp_path)
    folder = tmp_path / capture.FOLDER
    folder.mkdir()
    (folder / "subjects.json").write_text("{}", encoding="ascii")
    with pytest.raises(DataQualityError):
        capture.collect(tmp_path, fetch=True)
    assert not (folder / "pdf").exists()
