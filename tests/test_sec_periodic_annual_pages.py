import pytest

from deepstock.data.store import DataQualityError

from scripts import report_sec_periodic_annual_pages as pages


@pytest.mark.parametrize("style,at", [
    ("page-break-after: always", 4), ("page-break-before:always; color: blue", 1),
    ("BREAK-BEFORE:page !important", 1), ("break-after: recto", 4),
])
def test_visible_declarations(style, at):
    pytest.importorskip("lxml")
    text, marks = pages.breaks(f"<body>A<div style='{style}'>BBB</div>C</body>")
    assert len(text) == 5 and [m["position"] for m in marks] == [at]


def test_hidden_elements_and_duplicates():
    pytest.importorskip("lxml")
    html = ("<body>A<div style='display:none;page-break-after:always'>Hidden</div>"
            "<script style='page-break-before:always'>Skip</script><b hidden>ignore</b>"
            "<p style='page-break-after:always'>B</p><div style='break-before:page'>C</div>"
            "<div style='break-after:avoid'>D</div></body>")
    text, marks = pages.breaks(html)
    assert text.lower() == "abcd" and [m["position"] for m in marks] == [2, 2]
    r = pages.location([2], [2], 1, 3)
    assert r["next_breaks"] == 1 and not r["same_page"][0]


@pytest.mark.parametrize("prefix,kind", [("TableOfContents", "contents"), ("112", "page"),
                                          ("7TableOfContents", "page_contents"), ("company", "other"),
                                          ("", "exact")])
def test_only_preceding_markup(prefix, kind):
    text = "12"+prefix+"Risk"
    info = pages.preceding(text, [2], [0, 2, len(text)], 2+len(prefix))
    assert info["prefix"] == kind and info["number"]
    assert pages.preceding(text, [], [0, 2], 2)["prefix"] == "not_declared"


def test_touching_page_coordinates_are_not_added_twice():
    result = pages.location([10, 20, 24], [10], 10, 20)
    assert result["next_breaks"] == 1 and result["exact_target"] and result["same_page"] == [True]
    with pytest.raises(DataQualityError):
        pages.location([10, 10, 20], [11], 11, 21)
