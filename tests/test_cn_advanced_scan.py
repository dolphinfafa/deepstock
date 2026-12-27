from copy import deepcopy
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_advanced_scan as scan
from scripts.report_cn_correction_evidence import amount


def specimen(scale, box=None, number="11,345,670.02", label="\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"):
    origin = box or [0, 0]
    points = [(241, 73, "\u5408\u5e76\u5229\u6da6\u8868"), (267, 89, "2016\u5e74\u7b2c3\u5b63\u5ea6"), (475, 108, "\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143"),
              (68, 503, label), (413, 503, number), (413, 491, "12,000,000.00"),
              (292, 503, "-5,000,000.00"), (474, 503, "9,000,100.00")]
    points.extend((x, 121, t) for x, t in zip(scan.COLUMNS, scan.EXPECTED))
    return [[[round((x - origin[0]) * scale), round((y - origin[1]) * scale), 10, 10, t]] for x, y, t in points
            if not box or (box[0] <= x < box[2] and box[1] <= y < box[3])]


def test_ocr_lead_requires_physical_parent_row_and_exact_position():
    reading = scan.read(specimen(2.6), 2.6, None)
    assert reading["matched"] == [413, 503, amount(1134567002)]
    assert not scan.read(specimen(2.6, label="\u51c0\u5229\u6da6"), 2.6, None)["matched"]
    for issue in ("11.345,670.02", "11,345,670,02", "I1,345,670.02", "\u4e0011,345,670.02", "11,345,670.02%"):
        assert not scan.read(specimen(2.6, number=issue), 2.6, None)["matched"]
    row = specimen(2.6)
    with pytest.raises(DataQualityError):
        scan.read(row + [row[4]], 2.6, None)
    row[-1][0][-1] = scan.EXPECTED[2]
    with pytest.raises(DataQualityError):
        scan.read(row, 2.6, None)


def test_grid_conserves_failures_and_roundtrips_even_when_scales_differ():
    full = [scan.read(specimen(s), s, None) for s in scan.SCALES]
    strips = [scan.read(specimen(s, b), s, b) for b in scan.STRIPS for s in scan.CLOSE]
    assert json.loads(json.dumps([full, strips])) == [full, strips]
    full[0]["matched"] = None
    result = scan.assess(full, strips)
    assert result["readable"] == 9 and result["lines"] == 10
    assert result["headers"]["2"] == 12
    with pytest.raises(DataQualityError):
        scan.assess(full[1:], strips)
    less = deepcopy(strips)
    for item in less:
        if item["scale"] != 6:
            item["headers"].remove(2)
    with pytest.raises(DataQualityError):
        scan.assess(full, less)
    full[1]["matched"][2] = amount(4321)
    with pytest.raises(DataQualityError):
        scan.assess(full, strips)
