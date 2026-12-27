"""Keep repeat-only EPS diagnostics independent of accounting and of the original accepted population."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_repeat_check as links
from scripts import report_sec_repeated_exhibits as repeat

NOW = "2024-06-30"
OLD = "2023-06-30"
ORIGINAL = dict(current="repeated", earlier="unavailable", end=NOW, lag_days=2, paired=False)


def lines(table=1, version="same"):
    return [dict(version=version, table=table, end=d, row=i + 2, start=i, label_sha=k, column=[col, col + 1],
                 form="10-Q", kind=k, signed=("1.00" if d == NOW else "-0.10"))
            for d, col in ((NOW, 1), (OLD, 2)) for i, k in enumerate(repeat.KINDS)]


@pytest.fixture
def verified(monkeypatch):
    def inspect(rows):
        return repeat.inspect(rows, {"same": b"a", "second": b"b"}, ORIGINAL)

    monkeypatch.setattr(repeat, "verify", lambda *args: ["verified", "verified"])
    return inspect


def test_repeated_tables_do_not_count_as_independent_events(verified):
    out = verified(lines() + lines(2))
    assert out["status"] == "multiple" and out["strict"] and len(out["checks"]) == 2
    assert out["main"]["tables"] == 2 and out["main"]["documents"] == 1
    assert all("signed" not in c for t in out["checks"] for part in ("main", "prior") for c in t[part])
    other = verified(lines() + lines(version="second"))
    assert other["main"]["documents"] == 2 and other["accepted"]


@pytest.mark.parametrize("n, amount, reason", [
    (4, "-1.00", "main_conflict"), (6, "0.10", "prior_conflict"),
    (5, "1.0", "main_different_precision"), (7, "-0.100", "prior_different_precision"),
])
def test_no_choice_between_signs_or_precisions(verified, n, amount, reason):
    sample = lines() + lines(2)
    sample[n]["signed"] = amount
    out = verified(sample)
    assert out["status"] == reason and not out["accepted"] and not out["checks"]


def test_all_locations_are_required_at_both_dates(verified):
    sample = lines()
    assert verified(sample + lines(2)[:1])["status"] == "main_unpaired_location"
    assert verified(sample + lines(2)[:-1])["status"] == "prior_unpaired_location"
    assert verified(sample + lines(2)[:2])["status"] == "different_locations"
    assert verified(sample + [sample[1]])["status"] == "main_within_column"
    assert verified(sample + [dict(c, end="2023-06-27") for c in sample[2:]])["status"] == "multiple_dates"
    assert verified(sample[:2])["status"] == "no_date"
    assert verified([])["status"] == "absent"
    assert verified(sample + [dict(c, column=[5, 6]) for c in sample[:2]])["status"] == "main_ambiguous_columns"
    sample[-1]["label_sha"] = "changed"
    assert verified(sample)["status"] == "different_locations"


def test_physical_columns_must_not_overlap(verified):
    sample = lines()
    sample[2]["column"] = sample[3]["column"] = [1, 3]
    assert verified(sample)["status"] == "overlap"
    sample[0]["row"] = sample[1]["row"]
    assert verified(sample)["status"] == "main_same_row"
    sample[0]["column"] = [1, 1]
    with pytest.raises(DataQualityError):
        verified(sample)


def test_same_reading_rule_is_required_everywhere(verified, monkeypatch):
    def check(raw, pair):
        return ["verified", "bad"] if pair[0]["table"] == 1 else ["bad", "verified"]

    monkeypatch.setattr(repeat, "verify", check)
    assert verified(lines() + lines(2))["status"] == "reader"
    monkeypatch.setattr(repeat, "verify", lambda *a: ["markup", "verified"])
    assert not verified(lines() + lines(2))["strict"]


def test_check_every_original_table_and_both_dates(verified):
    samples = lines() + lines(2)
    root = dict(links={"same": dict(direct=True, visible=True)})
    original = dict(source={"version": "same"}, cells=samples)
    reports = dict(current=dict(form="10-Q", period=NOW), candidates=[dict(period=OLD)])
    eps = {kind: {k: dict(state="unique", signed=value, end=day)
                  for k, value, day in (("current", "1.00", NOW), ("prior", "-0.10", OLD), ("copy", "-0.10", OLD))}
           for kind in repeat.KINDS}
    eps["all_single"] = True
    checked = verified(samples)

    def compare():
        return links.by_table("10-Q", checked, ORIGINAL, root, original, reports, eps)

    assert compare()["result"]["status"] == "matched" and compare()["tables"] == [1, 2]
    eps["basic"]["prior"]["signed"] = "0.10"
    assert compare()["result"]["status"] == "different"
    samples[-1]["signed"] = "0.20"
    with pytest.raises(DataQualityError):
        compare()
    checked["checks"][1] = checked["checks"][0]
    with pytest.raises(DataQualityError):
        compare()
