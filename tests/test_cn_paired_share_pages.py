"""A pair of headings can identify candidate pages without describing an amount."""
from scripts.cn_paired_share_pages import inspect_pages, population, regions


def group(left, right=None):
    return regions({"pages": {"pdfium": left, "pypdf": left if right is None else right}})


def test_headers_and_continuation_must_be_present_in_both_readings():
    heading = "\u672c\u6b21\u53d8\u52a8\u524d \u6570\u91cf \u672c\u6b21\u53d8\u52a8\u589e\u51cf \u672c\u6b21\u53d8\u52a8\u540e \u6570\u91cf \u5355\u4f4d: \u80a1"
    rows = "\u6709\u9650\u552e\u6761\u4ef6\u80a1\u4efd \u65e0\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a1\u4efd \u4eba\u6c11\u5e01\u666e\u901a\u80a1"
    tail = "\u80a1\u4efd\u603b\u6570"
    report = group([heading, rows, tail])
    assert "twice" in report["1"]["both"]
    assert inspect_pages(report)["movement"] == [[1, 3]]
    unpaired = group([heading, rows, tail], [heading, rows])
    assert not inspect_pages(unpaired)["movement"] and "total" in unpaired["3"]["extra"]
    assert not inspect_pages(group([heading, rows, "", tail]))["movement"]


def test_unchanged_language_and_holder_list_are_not_a_count_table():
    view = group(["\u80a1\u4efd\u603b\u6570\u53ca\u80a1\u672c\u7ed3\u6784\u672a\u53d1\u751f\u53d8\u5316\uff0c\u524d\u5341\u540d\u80a1\u4e1c\u6301\u6709\u65e0\u9650\u552e\u6761\u4ef6\u80a1\u4efd"])
    assert "holders" in view["1"]["both"]
    assert inspect_pages(view)["unchanged"] == [1]
    assert not inspect_pages(view)["movement"]


def test_distribution_and_effective_date_terms_are_independent():
    view = group(["\u672c\u6b21\u6743\u76ca\u5206\u6d3e\u4ee5\u80a1\u6743\u767b\u8bb0\u65e5\u603b\u80a1\u672c\u4e3a\u57fa\u6570\u3002", "\u5df2\u5b8c\u6210\u767b\u8bb0\uff0c\u6709\u9650\u552e\u80a1\u4efd\u3002", "\u5355\u4f4d\uff1a\u4e07\u80a1"])
    notes = inspect_pages(view)
    assert notes["distribution"] == [1] and notes["implementation"] == [2]
    assert "scaled" in view["3"]["both"] and "unit" not in view["3"]["both"]

def test_overlapping_pages_are_counted_only_once_per_issuer():
    packet = {"records": {"a": {"events": {"movement": [[1, 2]]}}, "b": {"events": {"unchanged": [2]}}}}
    doc = dict(code="600001", form="full", standard=True)
    counts = population(packet, {"a": doc, "b": doc})
    assert counts["all"] == counts["full_either"] == counts["full_movement"] == counts["full_stable"] == 1
