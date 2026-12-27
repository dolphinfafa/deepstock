"""Synthetic controls for the two explanatory SEC EPS reviews."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_sec_intervening as primary
from scripts import capture_sec_intervening_exhibits as exhibits
from scripts import capture_sec_spacing_supplement as source
from scripts import report_sec_intervening_revision as dated
from scripts import report_sec_spacing_revision as revision
from scripts import report_sec_spacing_versions as versions


def test_one_url_one_get_and_reserve(tmp_path, monkeypatch):
    url = "https://www.sec.gov/Archives/sample"
    free = 12 * 2**30 + 3 * source.MAX_BODY_BYTES
    disk = SimpleNamespace(free=free)
    monkeypatch.setattr(source.shutil, "disk_usage", lambda _: disk)
    check = source.allow(url, tmp_path)
    request = SimpleNamespace(method="GET", url=url)
    with pytest.raises(DataQualityError):
        check(request)
    disk.free += 1
    for bad in (SimpleNamespace(method="POST", url=url), SimpleNamespace(method="GET", url=url + "/more")):
        with pytest.raises(DataQualityError):
            check(bad)
    check(request)
    with pytest.raises(DataQualityError):
        check(request)


def test_orphan_and_unknown_response(tmp_path):
    (tmp_path / "receipts").mkdir()
    (tmp_path / "responses").mkdir()
    (tmp_path / "responses" / "body.json").touch()
    with pytest.raises(DataQualityError):
        source.inspect_folder(tmp_path, {"a"})
    (tmp_path / "receipts" / "a.json").touch()
    assert source.inspect_folder(tmp_path, {"a"}) == {"a"}
    with pytest.raises(DataQualityError):
        source.inspect_folder(tmp_path, {"b"})


def test_persist_rechecks_saved_contents(tmp_path):
    first = source.preserve(tmp_path, "early", dict(raw="period", **source.LOCKS), save=True)
    file = tmp_path / "early" / (first + ".json")
    file.write_text("{}", encoding="ascii")
    with pytest.raises(DataQualityError):
        source.preserve(tmp_path, "early", dict(raw="period", **source.LOCKS), save=True)


def notices():
    return [dict(cik=str(primary.CIK), accession=key, primary_document="test.htm", form="8-K", items_raw="9.01, 2.02",
                 report_date=d, filing_date=d, acceptance_bulk=d + "T15:01:02Z")
            for key, d in zip(primary.ORDER, primary.DAYS, strict=True)]


def test_exact_item_all_four_and_earlier():
    items = notices()
    last = "2024-04-17T12:10:11+00:00"
    extras = [dict(items[0], **changes) for changes in (dict(items_raw="12.02"), dict(form="8-K/A"),
                                                        dict(filing_date=last[:10]))]
    data = primary.sequence(list(reversed(items + extras)), "utc", last)
    assert [v["accession"] for v in data] == primary.ORDER
    for changes in (dict(cik="1234"), dict(items_raw="9.01"), dict(report_date=primary.DAYS[1]),
                    dict(acceptance_bulk=last[:-6]), dict(accession=primary.ORDER[2])):
        with pytest.raises(DataQualityError):
            primary.sequence([dict(items[0], **changes)] + items[1:], "utc", last)
    with pytest.raises(DataQualityError):
        primary.sequence(items + items[:1], "utc", last)


def test_supplements_need_a_single_visible_unambiguous_link():
    records = []
    for key, name in zip(primary.ORDER, primary.NAMES, strict=True):
        html = f'<a href="#part">jump</a><a href="a">a</a><a href="{name}"><b>99.2</b></a><a href="b">b</a>'
        row = dict(accession=key, accepted=date(2023, 5, 1).isoformat())
        records.append(dict(links=primary.links(html), source=row, receipt=dict(item=key)))
    assert [r["url"].split("/")[-1] for r in primary.supplemental(records)] == primary.NAMES
    for bad in (["bad.htm", "99.2", True], [primary.NAMES[0], "99.2", False], [primary.NAMES[0], "99.1", True]):
        records[0]["links"][1] = bad
        with pytest.raises(DataQualityError):
            primary.supplemental(records)
    records[0]["links"][1] = [primary.NAMES[0], "99.2", True]
    records[0]["links"][0] = ["other", "99.2", True]
    with pytest.raises(DataQualityError):
        primary.supplemental(records)


def test_exhibit_fails_before_missing_prefix_or_unverified_download(tmp_path, monkeypatch):
    rows = [dict(item=j) for j in range(4)]
    monkeypatch.setattr(exhibits, "queue", lambda: rows)
    monkeypatch.setattr(exhibits, "DEST", tmp_path)
    monkeypatch.setattr(exhibits, "get", lambda *_: pytest.fail("Unexpected transport"))
    monkeypatch.setattr(exhibits, "version", lambda *_: pytest.fail("Unexpected read"))
    for name in (source.pin(rows[1]) + ".json.gz", "incomplete.part", "other.json.gz"):
        dirty = tmp_path / name
        dirty.touch()
        with pytest.raises(DataQualityError):
            exhibits.capture_all()
        dirty.unlink()
    with pytest.raises(DataQualityError):
        exhibits.capture_all()


@pytest.mark.parametrize("text", ["$0.3", "\u2014", "-", "(0.30)", "($0.30", "-$0.30", "$0,30", "1.00"])
def test_reject_ambiguous_currency_and_sign(text):
    with pytest.raises(DataQualityError):
        dated.amount_at([(0, 3, "Basic EPS"), (3, 5, text)], "basic", 3, 6)


def test_only_one_matching_quarter_with_verified_horizon():
    rows = [[] for _ in range(53)]
    rows[4] = [(3, 24, "Quarter Ended")]
    rows[5] = [(3, 6, "Jun 30, 2023"), (9, 12, dated.DATE)]
    rows[52] = [(0, 3, "Diluted EPS"), (3, 5, "$2.13"), (9, 11, "($0.82)")]
    assert dated.opening(rows, 1, "diluted") == Decimal("-0.82")
    with pytest.raises(DataQualityError):
        dated.opening(rows, 0, "diluted")
    rows[4] = [(3, 24, "Year Ended")]
    with pytest.raises(DataQualityError):
        dated.opening(rows, 1, "diluted")
    rows[4] = [(3, 24, "Quarter Ended")]
    rows[5].append((15, 18, dated.DATE))
    with pytest.raises(DataQualityError):
        dated.opening(rows, 1, "diluted")


def test_restated_three_amounts_must_be_signed_and_match_both_sources():
    rows = [[] for _ in range(29)]
    rows[4] = [(k, k + 3, name) for k, name in zip((3, 9, 15), dated.REVISED, strict=True)]
    rows[5] = [(3, 18, "Quarter Ended")]
    rows[6] = [(k, k + 3, dated.DATE) for k in (3, 9, 15)]
    rows[27] = [(0, 3, "Basic EPS"), (3, 5, "$3.15"), (9, 10, "$"), (10, 11, "(0.05)"), (15, 17, "$3.10")]
    a, b = dated.token("3.15"), dated.token("3.10")
    assert dated.bridge(rows, "basic", a, b) == [a, dated.token("-0.05"), b]
    for i, cell, replacement in ((4, 0, (3, 6, "As Restated")), (6, 1, (9, 12, "Jun 30, 2023")),
                                  (27, 3, (10, 11, "0.05")), (27, 4, (15, 17, "$3.11")),
                                  (27, 1, (4, 6, "$3.15"))):
        copy = [r[:] for r in rows]
        copy[i][cell] = replacement
        with pytest.raises(DataQualityError):
            dated.bridge(copy, "basic", a, b)
    with pytest.raises(DataQualityError):
        dated.bridge(rows, "basic", a, a)


def test_revised_prior_is_separate_from_missing_and_diluted_values():
    expected = dict(basic="a", diluted="b")
    assert versions.comparison(expected, dict(basic="a", diluted="a")) == dict(basic="same", diluted="different")
    assert versions.comparison(expected, dict(basic=None, diluted="b")) == dict(basic="unknown", diluted="same")
    with pytest.raises(DataQualityError):
        versions.comparison(expected, {"basic": "a"})


def test_signed_cents_and_printed_dash_require_explicit_context():
    assert revision.number("(0.09)", eps=True) == -9
    assert revision.number("(3,201)") == -3201
    assert revision.number("\u2014", dash=True) == 0
    for text in ("(0.9)", "-0.09", "\u2014", "2,30.14", "(0.09", "0.09)"):
        with pytest.raises(DataQualityError):
            revision.number(text, eps=True)
    data = [["Basic", "$", "(0.09)", "0.15", "0.45", "0.70"]]
    assert revision.values(data, 0, "Basic", eps=True) == [-9, 15]
    with pytest.raises(DataQualityError):
        revision.values(data, 0, "Basic", revision=True, eps=True)
    with pytest.raises(DataQualityError):
        revision.values(data, 0, "Diluted", eps=True)


def example():
    return dict(operating=-100, other=-1, pretax=-101, tax=3, net=-104, preferred=1, common=-105,
                basic=-53, diluted=-53, shares_basic=200, shares_diluted=200)


def test_signed_common_loss_and_both_weights():
    item = example()
    revision.reconcile(item)
    for field in item:
        with pytest.raises(DataQualityError):
            revision.reconcile(dict(item, **{field: 0}))


def test_prior_adjustment_checks_all_columns():
    old = example()
    new = dict(old, other=2, pretax=-98, tax=8, net=-106, common=-107, basic=-54, diluted=-54)
    revision.reconcile(new)
    rows = [[] for _ in range(26)]
    rows[18] = ["Total interest and other expense, net", "(1)", "3", "2"]
    rows[19] = ["Loss before taxes", "(101)", "3", "(98)"]
    rows[20] = ["Income tax expense", "3", "5", "8"]
    rows[21] = ["Net loss", "(104)", "(2)", "(106)"]
    rows[24] = ["Basic", "(0.53)", "(0.01)", "(0.54)"]
    rows[25] = ["Diluted", "(0.53)", "(0.01)", "(0.54)"]
    result = revision.adjustment(old, new, rows)
    assert result == dict(other=3, pretax=3, tax=5, net=-2, basic=-1, diluted=-1)
    rows[25][2] = "0.01"
    with pytest.raises(DataQualityError):
        revision.adjustment(old, new, rows)


def test_release_physical_order_and_inline_periods_are_mandatory():
    item = example()
    opening = [item, item]
    cells = [dict(kind=k, form="10-Q", table=6, row=i, end=end, signed="-0.53", column=col)
             for k, i in (("basic", 26), ("diluted", 27))
             for end, col in zip(revision.ENDS, ([4, 5], [10, 11]), strict=True)]
    facts = {k: {r: dict(state="unique", end=revision.ENDS[int(r != "current")], signed="-0.53")
                 for r in ("prior", "current", "copy")} for k in ("basic", "diluted")}
    assert not any(revision.compare(opening, opening, item, facts, cells)[0].values())
    with pytest.raises(DataQualityError):
        revision.compare(opening, opening, item, facts, cells[::-1])
    with pytest.raises(DataQualityError):
        revision.compare(opening, [dict(item, shares_basic=201), item], item, facts, cells)
    facts["diluted"]["copy"]["state"] = "duplicate"
    with pytest.raises(DataQualityError):
        revision.compare(opening, opening, item, facts, cells)
