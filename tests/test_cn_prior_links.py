"""Earlier name evidence is independent of any supplier amount or future identity."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_prior_documents as docs
from scripts import report_cn_prior_covers as covers
from scripts import report_cn_prior_links as links
from scripts import report_cn_prior_names as names


def inputs():
    subject = dict(code="000001", org="A", name="legal", day="20191020", period="20190930", title="unmarked",
                   status="name_only", supports=[])
    reading = dict(subject, complete=True)
    record = dict(organization="A", code="000001", path="a", period="20181231", day="20190430", role="summary")
    chosen = dict(chosen=[record], warnings=[])
    cover = dict(valid=True, name="legal", code="000001", period="20181231", status="direct", form="summary")
    return subject, reading, chosen, {"a": cover}, {"legal": {("000001", "A")}}


def test_additional_directory_intervals_stop_before_existing_search():
    subject, *_ = inputs()
    scope = names.uncovered({"p": subject}, {"000001": ["20180430"]})
    assert scope == {"000001": ["A", "20180418", "20180429"]}
    assert names.uncovered({"p": subject}, {"000001": ["20180331"]}) == {}
    with pytest.raises(DataQualityError):
        names.uncovered({"p": subject, "q": dict(subject, org="B")}, {})


def test_early_identity_dates_and_budget_are_distinct_from_the_amount_scope(monkeypatch):
    item = {"finalpage/2010-04-20/123.PDF": ["20091231", "000001", 199]}
    monkeypatch.setattr(docs, "A_ADDITIONAL", docs.pin(item))
    docs.check_inputs(item, docs.A_ADDITIONAL)
    assert docs.collection(False, True) == (361, 117761, docs.A_ADDITIONAL, 192 * 2**20)
    with pytest.raises(DataQualityError):
        docs.collection(True, True)
    with pytest.raises(DataQualityError):
        docs.check_inputs(item, docs.Y_ADDITIONAL)


def test_independent_reader_evidence_and_fixed_opening_window(monkeypatch):
    identity = dict(legal="legal", corrected="exact", original="exact", printed="label", doubled=False)
    monkeypatch.setattr(covers, "identify", lambda pages, *_: dict(identity, printed=pages[0]))
    monkeypatch.setattr(covers, "summary_title", lambda pages, _: True)
    data = dict(pages=dict(pdfium=["label"], pypdf=["market_row"]), readers=covers.VERSIONS,
                issues=dict(pdfium=[], pypdf=[]))
    choice = inputs()[2]["chosen"][0]
    row = covers.inspect(data, "000001", "20181231")
    assert links.validate(row, choice)
    assert not links.validate(row, dict(choice, role="full"))
    with pytest.raises(DataQualityError):
        links.validate(dict(row, name="different"), choice)
    data["pages"]["pypdf"] = ["absent"]
    assert not links.validate(covers.inspect(data, "000001", "20181231"), choice)
    data["pages"]["pypdf"] = ["label"] * 11
    with pytest.raises(DataQualityError):
        covers.inspect(data, "000001", "20181231")


@pytest.mark.parametrize("changes", [dict(day="20191020"), dict(day="20190201", period="20190930"),
                                     dict(day="20180417", period="20171231"), dict(organization="B"),
                                     dict(code="000002")])
def test_no_equal_or_remote_date_later_year_or_different_issuer(changes):
    args = inputs()
    args[2]["chosen"][0].update(changes)
    with pytest.raises(DataQualityError):
        links.check(*args)


def test_corroboration_requires_both_views_preserves_missing_and_vetoes_competing_role():
    subject, reading, choices, docs_by_path, registry = inputs()
    assert links.check(subject, reading, choices, docs_by_path, registry)["source"] == "summary"
    choices["chosen"].append(dict(choices["chosen"][0], path="b", role="full"))
    assert links.check(subject, reading, choices, docs_by_path, registry)["missing"] == ["b"]
    docs_by_path["b"] = dict(docs_by_path["a"], form="full")
    assert links.check(subject, reading, choices, docs_by_path, registry)["source"] == "both"
    docs_by_path["b"]["name"] = "different"
    result = links.check(subject, reading, choices, docs_by_path, registry)
    assert result["warnings"] == ["a"] and result["conflicts"] == ["b"] and not result["supports"]
    del docs_by_path["b"]
    choices["warnings"].append(["20181231", "full", 2])
    assert links.check(subject, reading, choices, docs_by_path, registry)["source"] == "none"


def test_ambiguous_alias_revised_target_or_inferred_prior_cannot_link():
    subject, reading, choices, docs_by_path, registry = inputs()
    docs_by_path["a"]["status"] = "earlier"
    assert links.check(subject, reading, choices, docs_by_path, registry)["source"] == "none"
    docs_by_path["a"]["status"] = "direct"
    assert links.check(dict(subject, title="revised"), reading, choices, docs_by_path, registry)["source"] == "subject"
    registry["legal"].add(("000002", "B"))
    assert links.check(subject, reading, choices, docs_by_path, registry)["source"] == "ambiguous_name"
