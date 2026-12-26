"""An exhibit column must establish its own sign, reporting period and scope."""
import pytest

from scripts import report_sec_exhibit_eps as ex


def page(title="Three Months Ended", date="March 31, 2024", label="Net income per share", value="(1.12)"):
    return (f"<table><tr><th></th><th colspan='2'>{title}</th></tr>"
            f"<tr><th></th><th colspan='2'>{date}</th></tr>"
            f"<tr><td>{label}</td></tr><tr><td>Basic</td><td>$</td><td>0.15</td></tr>"
            f"<tr><td>Diluted</td><td>$</td><td>{value}</td></tr></table>")


def test_raw_signed_cell_with_row_and_column_coordinates():
    a, b = ex.scan(page())["cells"]
    assert (a["kind"], a["signed"], a["form"], a["end"]) == ("basic", "0.15", "10-Q", "2024-03-31")
    assert b["kind"] == "diluted" and b["signed"] == "-1.12"
    assert b["column"] == [2, 3] and b["row"] == 4
    assert ex.scan(page("52 Weeks Ended", "12/29/2023"))["cells"][0]["form"] == "10-K"
    assert ex.scan(page("Fiscal Year Ended", "Dec. 31, 2023"))["cells"][0]["end"] == "2023-12-31"


@pytest.mark.parametrize("label", ["Adjusted net income per share", "Non-GAAP EPS", "Net income from continuing operations per share",
                                  "Net earnings per share - discontinued operations", "Income per share outlook",
                                  "Weighted-average diluted shares outstanding", "Income per share growth", "Net income per share (CAD)"])
def test_no_nonstatutory_or_incomplete_concept(label):
    assert not ex.scan(page(label=label))["cells"]


def test_date_duration_and_issuer_tests_are_independent_of_amount():
    for title, day in (("Results", "June 30, 2024"), ("Quarter Ended", "2024"), ("Six Months Ended", "June 30, 2024"),
                       ("Year Ended", "February 30, 2024"), ("Quarter and Year Ended", "June 30, 2024")):
        assert not ex.scan(page(title, day))["cells"]
    cells = ex.scan(page())["cells"]
    target = dict(state="unique", signed="-1.120", end="2024-03-31")
    args = ("diluted", "10-Q", "2024-03-31")
    assert ex.classify(cells, *args, True, target) == "same"
    assert ex.classify(cells, *args, False, target) == "multiple_registrants"
    assert ex.classify(cells, *args, True, dict(target, signed="1.12")) == "different"
    assert ex.classify(cells, "diluted", "10-K", "2024-03-31", True, target) == "no_dated_exhibit_cell"
    assert ex.classify(cells * 2, *args, True, target) == "repeated_position"
    assert ex.classify([*cells, dict(cells[-1], signed="1.12")], *args, True, target) == "competing_values"


def test_column_group_must_actually_cover_the_amount():
    split = page().replace("Three Months Ended", "Three Months Ended March 31,").replace("March 31, 2024", "2024")
    assert len(ex.scan(split)["cells"]) == 2
    assert not ex.scan(page().replace("colspan='2'", "colspan='1'"))["cells"]
    crossed = "<table><tr><td></td><td rowspan='2'>basic</td></tr><tr><td colspan='2'>diluted</td></tr></table>"
    assert not ex.scan(crossed)["counts"].get("readable")
    assert not ex.scan(page().replace("<table>", "<table style='display: none'>"))["cells"]
    assert len(ex.scan("<table><tr><td>" + page() + "</td></tr></table>")["cells"]) == 2


def test_ambiguous_sign_precision_and_trailing_percent_are_not_amounts():
    for item in ("(1.0", "1.2)", "-", "0", "25.0%", "0.12345", "1 2.00", "+0.10", "(0.25%)"):
        assert ex.number(item) is None
    assert ex.number("($ .51)") == "-0.51"
    assert ex.number("\u2212$ 0.22") == "-0.22"
    for prefix, suffix in (("(", ")"), ("-", ""), ("", "%")):
        assert ex.dollars([(0, 1, prefix), (1, 2, "1.22"), (2, 3, suffix)], 1) is None
