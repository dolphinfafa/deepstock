"""No OCR tools or historical archives are required for these synthetic geometry checks."""
import numpy as np
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_scan_rows import BANDS, COLUMNS, PAGES, columns, crop, zones


def test_each_scheduled_primary_has_a_header_and_statement():
    assert sum(map(len, BANDS.values())) == 13
    assert sum(map(len, PAGES.values())) == 44
    for k, series in BANDS.items():
        for band, page, summary in [(series[0], COLUMNS[k][0], True), (series[-1], COLUMNS[k][1], False)]:
            left, right = columns(band, page, summary)
            assert left[2] < right[0] and left[1] == right[1]
            assert page[0] in PAGES[k]


def test_header_cannot_be_taken_from_the_wrong_cell_or_page():
    band = BANDS["63200114"][0]
    header = COLUMNS["63200114"][0]
    for index, change in ((0, 1), (3, 15), (4, -30), (2, 300)):
        row = list(header)
        row[index] += change
        with pytest.raises(DataQualityError):
            columns(band, row, True)


def test_include_the_sign_margin_and_reject_moved_words():
    band = (3, 12, 100, 200, 40, 720, 180, 300, 500)
    hit = dict(page=3, line=12, boxes=[[345, 135, 145, 37, 90]])
    regions = zones(band, hit)
    assert regions["number"][0] == 303
    assert regions["label"][2] < regions["number"][0]
    assert regions["context"][0] < 40 and regions["context"][2] > 720
    for patch in (dict(page=4), dict(line=13), dict(boxes=[]),
                  dict(boxes=[[313, 135, 165, 38, 90]]), dict(boxes=[[345, 135, 165, 37, 90]])):
        with pytest.raises(DataQualityError):
            zones(band, {**hit, **patch})


def test_extract_unmodified_grayscale_pixels_at_each_scale():
    image = np.arange(100, dtype=np.uint8).reshape(10, 10)
    box, raw = crop(image, [1, 2, 5, 6], 275)
    assert raw == b"P5\n4 4\n255\n" + image[2:6, 1:5].tobytes()
    assert box == [1, 2, 5, 6]
    assert crop(image, [1, 2, 5, 6], 400)[0] == [1, 3, 7, 9]
    for dpi, rect in [(240, box), (400, [1, 3, 7, 9]), (275, [-1, 5, 6, 7])]:
        with pytest.raises(DataQualityError):
            crop(image, rect, dpi)
