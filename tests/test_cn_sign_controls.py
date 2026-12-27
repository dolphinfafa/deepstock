"""Keep physical readings, identity, older revisions and individual historical dates independent."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_sign_controls as controls


def test_name_proof_needs_direct_earlier_code_and_no_competition():
    code = "000123"
    name = "a"*64
    owner = dict(name=name, status="direct")
    auxiliary = dict(name=name, status="name_only")
    known = controls.panel({"a": (code, "20130422", owner), "b": (code, "20120401", auxiliary),
                            "c": ("000124", "20140422", owner)})
    for day in ("20120420", "20130422"):
        assert controls.identify(auxiliary, code, day, known) == ("name_only", [])
    assert controls.identify(auxiliary, code, "20130423", known) == ("earlier_name", ["a"])
    assert controls.identify(auxiliary, code, "20140422", known) == ("conflict", ["c"])


def paper():
    pair = dict(printed=["current", "after"], issuer="A", mode="interval")
    return dict(name="A", disputes=[False]*3, native=[[2, "explicit", "current", "after", "before"]],
                table=dict(status="verified", tables={"x": pair}))


def test_physical_and_ordinary_must_agree():
    doc = paper()
    entry = dict(amount="after", kind="4", earlier_test=["before_unconfirmed"])
    result = controls.tests("comparison", entry, doc, "before")
    assert result["flags"] == ["before_unconfirmed"] and result["native"] and result["physical"]
    doc["table"]["tables"]["x"]["printed"][-1] = "before"
    result = controls.tests("comparison", entry, doc, "other")
    assert result["flags"] == ["before_unconfirmed", "disagreement", "earlier_mismatch"]
    assert not result["physical"] and result["native"]


def test_document_title_cannot_establish_column_period():
    doc = paper()
    doc["table"]["tables"]["x"].update(mode="cover", issuer="B")
    result = controls.tests("interim", dict(amount="current", kind="5", earlier_test=[]), doc, "x")
    assert result["flags"] == ["cover_only", "other_report_type", "preparer"]


@pytest.mark.parametrize("scope", ["four", "linked"])
def test_annual_term_required_only_in_original_four_role_review(monkeypatch, scope):
    def one(k, *args):
        return dict(path="z", day="20200310", legal="A", flags=["no_table"] if k == "annual" else [],
                    physical=k != "annual")

    monkeypatch.setattr(controls, "role", one)
    row = dict(scope=scope, positions={k: {} for k in controls.COLUMNS}, symbol="abc", cutoff="20200331", pair="x",
               quoted_normal=False)
    output = controls.compare(row, {}, {}, {})
    assert ("annual" in output["fields"]) == (scope == "four")
    assert output["result"] == ("same_identity" if scope == "linked" else "missing_reading")


def test_two_named_versions_or_no_source():
    base = dict(period="20180930", date="20181023", versions="ignored", timeline=["20181023"], earlier_test="tie")
    for paths, expected in [([], "missing"), (["a", "b"], "tie")]:
        field = controls.role("interim", dict(base, originals=paths), {}, {}, {}, {})
        assert field["flags"] == [expected] and "path" not in field


def test_same_code_different_names_is_not_continuity(monkeypatch):
    def one(k, *args):
        return dict(path="z", day="20200310", legal="first" if k == "interim" else "later", flags=[], physical=True)

    monkeypatch.setattr(controls, "role", one)
    row = dict(scope="linked", positions={k: {} for k in controls.COLUMNS}, symbol="abc", cutoff="20200331",
               pair="x", quoted_normal=False)
    assert controls.compare(row, {}, {}, {})["result"] == "different_names"


def test_changed_interim_day_not_a_valid_before_column():
    data = dict(period="20180930", date="20181023", versions="x", originals=["x"], timeline=[], earlier_test=[])
    sample = dict(documents={"x": ["000120", "20180930", "20181023", "b"*64]})
    with pytest.raises(DataQualityError):
        controls.role("interim", data, dict(cutoff="20181023"), sample, {"x": paper()}, {})
