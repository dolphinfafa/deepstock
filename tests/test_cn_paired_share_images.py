"""Keep each native blank even where local OCR sees some words."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_paired_share_images import ENGINES, blank_pages, hints, route


def sample():
    return (dict(source="local", issues={k: [] for k in ENGINES}, pages={k: ["a", " ", "b"] for k in ENGINES}),
            dict(clean=True, source="local", blank=1, lengths=[3, 3]))


def test_shared_empty_text_needs_two_views():
    doc, entry = sample()
    assert blank_pages(doc, entry) == [2]
    doc["pages"][ENGINES[1]][1] = "some text"
    with pytest.raises(DataQualityError):
        blank_pages(doc, entry)


def test_unknown_reading_status_cannot_imply_image_only():
    doc, entry = sample()
    doc["issues"][ENGINES[0]].append(2)
    with pytest.raises(DataQualityError):
        blank_pages(doc, entry)


def test_empty_ocr_and_unrestricted_class_remain_search_only():
    assert hints([]) == {"nonempty": False, "tags": []}
    tags = hints([[[0, 0, 1, 1, "\u65e0\u9650\u552e\u6761\u4ef6\u80a1\u4efd"]]])
    assert tags["nonempty"] and "unrestricted" in tags["tags"] and "restricted" not in tags["tags"]


def test_new_receipt_depends_on_file_version_page_and_engine(tmp_path):
    a, ref = route(tmp_path, "paper", "one", 2, 1)
    assert a.name == "scans" and ref[:5] == ["paired", "paper", "one", 2, 1]
    assert route(tmp_path, "paper", "two", 2, 1)[1] != ref
    assert route(tmp_path, "paper", "one", 2, 2)[1] != ref
