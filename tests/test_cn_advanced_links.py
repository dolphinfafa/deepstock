"""Preserve the old explanation, strict independent links and all unresolved dates."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_advanced_links as links
from scripts import report_cn_advanced_names as names


def setup(title="unmarked", old=False):
    item = dict(code="000001", period="20190630", day="20190829", organization="A1", name="digest", title=title)
    choice = dict(period="20181231", day="20190425", code="000001", organization="A1", role="summary", path="earlier")
    cover = dict(status="direct", code="000001", name="digest", period="20181231", form="summary", valid=True)
    record = dict(name="digest", status="name_only", complete=True)
    fields = dict(code="000001", period="20190630", stamp="20190829", label=title, status="earlier" if old else "name_only",
                  anchors=["first"] if old else [], value="secret", warnings=["quarter_warning"])
    return ({"p": item}, {"p": dict(chosen=[choice], warnings=[])} if title == "unmarked" else {},
            {"earlier": cover}, {"p": record}, {"digest": {("000001", "A1")}}), {"p": fields}


def test_standalone_and_supplement_are_not_interchangeable():
    inputs, papers = setup(old=True)
    outcome = names.decisions(*inputs)
    assert outcome["p"]["source"] == "summary"
    assert links.apply(papers, outcome, "supplement")["p"]["anchors"] == ["earlier", "first"]
    assert links.apply(papers, outcome, "strict")["p"]["anchors"] == ["earlier"]
    assert papers["p"]["anchors"] == ["first"]
    inputs[-1]["digest"].add(("000002", "A2"))
    outcome = names.decisions(*inputs)
    assert outcome["p"]["source"] == "ambiguous_name"
    strict = links.apply(papers, outcome, "strict")["p"]
    assert strict["status"] == "name_only" and strict["warnings"] == ["quarter_warning"] and strict["value"] == "secret"
    assert links.apply(papers, outcome, "supplement") == papers
    with pytest.raises(DataQualityError):
        links.apply(papers, {}, "strict")
    with pytest.raises(DataQualityError):
        links.apply(papers, outcome, "replace")


def test_marked_titles_have_no_new_links_and_can_lose_old_support():
    inputs, papers = setup("cancelled", old=True)
    outcome = names.decisions(*inputs)
    assert outcome["p"]["source"] == "subject" and not outcome["p"]["supports"]
    assert links.apply(papers, outcome, "strict")["p"]["status"] == "name_only"
    assert links.apply(papers, outcome, "supplement") == papers
    outcome["p"]["supports"].append("earlier")
    with pytest.raises(DataQualityError):
        links.apply(papers, outcome, "supplement")
    inputs[1]["p"] = dict(chosen=[], warnings=[])
    with pytest.raises(DataQualityError):
        names.decisions(*inputs)


def test_day_period_conflicts_and_vetoes():
    inputs, papers = setup()
    decisions = names.decisions(*inputs)
    assert links.apply(papers, decisions, "strict")["p"]["status"] == "earlier"
    inputs[1]["p"]["warnings"] = [["20181231", "full", 2]]
    assert names.decisions(*inputs)["p"]["warnings"] == ["earlier"]
    inputs[1]["p"]["warnings"] = []
    inputs[2]["earlier"]["form"] = "full"
    assert names.decisions(*inputs)["p"]["conflicts"] == ["earlier"]
    del inputs[2]["earlier"]
    assert names.decisions(*inputs)["p"]["missing"] == ["earlier"]
    inputs[1]["p"]["chosen"][0]["day"] = "20190829"
    with pytest.raises(DataQualityError):
        names.decisions(*inputs)
    decisions["p"]["day"] = "20190830"
    with pytest.raises(DataQualityError):
        links.apply(papers, decisions, "strict")


def test_transitions_preserve_gains_and_losses_even_if_unchanged_total():
    def sample(symbol, passed):
        return dict(issuer=symbol, cutoff="20190930", version="same", **{f: passed for f in links.FLAGS})

    first = [sample("a", True), sample("b", False), sample("c", True)]
    second = [sample("a", False), sample("b", True), sample("c", True)]
    delta = links.comparison(first, second)["exact"]
    assert delta["gains"]["months"] == delta["losses"]["months"] == delta["retained"] == 1
    assert delta["total"]["months"] == 2
    with pytest.raises(DataQualityError):
        links.comparison(first, list(reversed(second)))
