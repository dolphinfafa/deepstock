"""Synthetic two-reader fiscal captions, physical positions and negative controls for unshared income tables."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_unshared_income as income
from scripts import report_cn_income_controls as checks
from scripts import report_cn_income_months as months
from scripts import report_cn_unshared_income as registered
from scripts.cn_comparative_fields import amounts
from scripts.report_cn_correction_evidence import amount


def fixture(period="20190331", *, issuer="\u7f16\u5236\u5355\u4f4d:\u7532\u4e59\u4e19\u80a1\u4efd\u6709\u9650\u516c\u53f8", period_text=None,
            unit="\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01", header=None, owner=None, small=None, total=None, late=False,
            wrapped=False, label="\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6", shift=0):
    month = int(period[4:6])
    n = 4 if month == 9 else 2
    names = header if header is not None else next(income.headers(period))[1:]
    locations = [300, 444] if n == 2 else [240, 348, 456, 564]

    def cells(texts):
        return list(zip(locations, texts, strict=True))

    net = total or (["11.00", "-22.00"] if n == 2 else ["-2.25", "6.04", "11.00", "-22.00"])
    parent = owner or (["10.00", "-20.00"] if n == 2 else ["-2.50", "6.00", "10.00", "-20.00"])
    minority = small or (["1.00", "-2.00"] if n == 2 else ["0.25", "0.04", "1.00", "-2.00"])
    head = [[(40, "\u5408\u5e76\u5229\u6da6\u8868")], [(40, period_text or f"2019\u5e741\u2014{month}\u6708")]]
    if issuer:
        head.append([(40, issuer)])
    head.extend([[(40, unit)], [(40, "\u9879\u76ee"), *cells(names)], [(40, "\u4e00\u3001\u8425\u4e1a\u603b\u6536\u5165")]])
    body = [[(40, "\u4e94\u3001\u51c0\u5229\u6da6(\u51c0\u4e8f\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)"), *cells(net)]]
    if wrapped:
        body.extend([[(40, label[:-2]), *cells(parent)], [(40, label[-2:])]])
    else:
        body.append([(40, label), *cells(parent)])
    body.append([(40, "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca"), *cells(minority)])
    if late:
        body.insert(1, [(40, "\u6bcd\u516c\u53f8\u5229\u6da6\u8868")])
    pages = {}
    for pg, original in enumerate((head, body), 10):
        readers = {k: [] for k in income.READERS}
        for i, line in enumerate(original):
            for x, word in line:
                y = 680 - 28*i
                readers["pypdf"].append([x+shift, y, word])
                readers["pdfium"].extend([x + 4*j, y+3, v] for j, v in enumerate(word))
        pages[pg] = readers
    return pages


@pytest.mark.parametrize("p", ["20190331", "20190630", "20190930", "20191231"])
@pytest.mark.parametrize("wrapped", [True, False])
def test_ordered_header_and_attribution_both_years(p, wrapped):
    record = income.read(fixture(p, wrapped=wrapped), p)
    assert record["status"] == "matched" and record["page"] == 11 and record["title"] == 10
    assert record["columns"] == (4 if p.endswith("0930") else 2)
    assert record["issuer"] == income.pin("\u7532\u4e59\u4e19\u80a1\u4efd\u6709\u9650\u516c\u53f8")
    assert record["pair"] == [amount(1000), amount(-2000)]


def test_header_can_be_missing_preparer_but_cannot_invent_one():
    record = income.read(fixture(issuer=None), "20190331")
    assert record["issuer"] is None


@pytest.mark.parametrize("opts", [
    {"owner": ["-10.00", "-20.00"]}, {"small": ["1.00", ""]},
    {"small": ["1.00", "(2.00)"]}, {"total": ["11.00", "-21.99"]},
    {"owner": ["10.00", "\u221220.00"]}, {"owner": ["10.00", "-0.00"]},
    {"owner": ["10.00", "-20.000"]}, {"owner": ["10.00", "-20.00%"]},
    {"header": ["2018\u5e74\u7b2c\u4e00\u5b63\u5ea6", "2019\u5e74\u7b2c\u4e00\u5b63\u5ea6"]}, {"unit": "\u5355\u4f4d:\u5143"},
    {"unit": "\u5355\u4f4d:\u5343\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01"}, {"unit": "\u5355\u4f4d:\u5143\u5e01\u79cd:\u7f8e\u5143"},
    {"period_text": "2019\u5e747-9\u6708"}, {"period_text": "2018\u5e741-3\u6708"},
    {"label": "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u7efc\u5408\u6536\u76ca\u603b\u989d"}, {"shift": 7}, {"late": True},
])
def test_keep_malformed_or_inconsistent_rows_out(opts):
    result = income.read(fixture(**opts), "20190331")
    assert result["status"] != "matched" and "pair" not in result


def test_september_checks_first_two_columns_before_accepting_ytd():
    grid = fixture("20190930", small=["0.24", "0.04", "1.00", "-2.00"])
    assert income.read(grid, "20190930")["status"] == "attribution"
    invalid = fixture("20190930", header=["\u672c\u671f\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d", "\u672c\u671f\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d"])
    assert income.read(invalid, "20190930")["status"] == "columns"


def test_one_reader_cannot_bridge_amount_or_alignment():
    rows = fixture()
    rows[11]["pypdf"] = [[x, y, s.replace("11.00", "10.00")] for x, y, s in rows[11]["pypdf"]]
    assert income.read(rows, "20190331")["status"] == "readers"
    a = income.review(fixture(), "20190331", "pdfium")
    b = income.review(fixture(), "20190331", "pypdf")
    for name in ("title", "pages", "labels", "monetary", "column", "issuer"):
        assert income.decision(a, dict(b, **{name: "changed"}), "20190331")["status"] == "different_" + name


def test_physical_partition_requires_separate_runs_and_non_overlapping_cells():
    d = dict(text="10.00-20.00", page=10, y=40, line=20)
    assert income.value(dict(d, runs=[(240, "10.00-20.00")]), 2) is None
    assert income.value(dict(d, runs=[(240, "10.00"), (240, "-20.00")]), 2) is None
    assert income.value(dict(d, runs=[(240, "10.00"), (330, "-"), (370, "20.00")]), 2) is None
    assert not income.positions({"positions": [[220, 240], [300, 325]], "left": 60},
                                [{"spans": [[200, 302], [360, 396]], "left": 90}])
    assert not income.bounds([{"runs": [(10, "\u9879\u76ee"), (30, "\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d")]}],
                             ("\u9879\u76ee", "\u672c\u671f\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d"))


def sample(year=False):
    period = "20191231" if year else "20190331"
    row = dict(period=period, status="direct", competing=False, quarters=[], physical={"readers": {}})
    for k in income.READERS:
        row[k] = dict(cells=[], quarters=[])
        row["physical"]["readers"][k] = []
    data = income.read(fixture(period), period)
    paper = dict(period=period, legal=data["issuer"], complete=True, publisher="direct", pages=40,
                 source_record=income.pin(row), native=amounts([]), label="unmarked", combined=amounts([]),
                 warnings=["no_shared_column"], native_warnings=["no_shared_column"], locations=[],
                 scope_blocked=[], signed_blocked=[])
    return row, paper, data


@pytest.mark.parametrize("field", ["issuer", "version", "warning", "position", "preparer", "reading", "before"])
def test_one_prior_objection_remains_a_veto(field):
    row, paper, data = sample()
    if field == "issuer":
        paper["publisher"] = "earlier"
    elif field == "version":
        paper["label"] = "revised"
    elif field == "warning":
        paper["native_warnings"].append("competing")
    elif field == "position":
        paper["scope_blocked"] = [11]
    elif field == "preparer":
        data["issuer"] = income.pin("other")
    elif field == "reading":
        row["physical"]["readers"]["pdfium"].append([10, 1, "", amount(-1000), amount(-2000)])
    else:
        row["pypdf"]["cells"].append([10, 1, "", *data["pair"], amount(1)])
    rejected = checks.exclusions(row, paper, data, None)
    assert rejected["status"] != "clear" and not rejected["pair"]


def test_quarter_controls_require_both_readers():
    row, paper, data = sample(True)
    q = [1, 2, *(amount(i) for i in range(7)), data["pair"][0]]
    row["pypdf"]["quarters"] = [q]
    assert checks.exclusions(row, paper, data, None)["status"] == "quarters"
    row["pdfium"]["quarters"] = [deepcopy(q)]
    row["quarters"] = [[q[0], *q[2:]]]
    assert checks.annual(row, data["pair"][0]) == "equal"
    row["pdfium"]["quarters"][0][-1] = amount(999)
    assert checks.annual(row, data["pair"][0]) == "different_sum"


@pytest.mark.parametrize("year", [False, True])
def test_new_statement_never_rewrites_original_native_record(year):
    row, paper, data = sample(year)
    initial = deepcopy(paper)
    entry = dict(checks.exclusions(row, paper, data, None), original=income.pin(row), period=row["period"])
    result, cells = months.insert(paper, [], entry)
    assert len(cells) == 1 and result["combined"]["current"] == data["pair"][0]
    assert result["combined"]["compared"] == (None if year else data["pair"][1])
    assert initial == paper and result["native"] == initial["native"] and result["native_warnings"]
    for change in (dict(label="cancelled"), dict(publisher="conflict"), dict(signed_blocked=[1])):
        with pytest.raises(DataQualityError):
            months.insert(dict(paper, **change), [], entry)


def test_frozen_addresses_and_all_files_represented_once():
    assert sum(v[2] for v in registered.POSITIONS.values()) == 1566
    assert sum(v[3] for v in registered.POSITIONS.values()) == 3289
    assert set(registered.POSITIONS) == set(registered.FIRST) == set(checks.MATRIX)
    assert sum(sum(v) for v in checks.MATRIX.values()) == 2061
