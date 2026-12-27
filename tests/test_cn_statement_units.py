"""Independent unit, signed glyph, accounting and publication constraints on fabricated pages."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_statement_units as units
from scripts import report_cn_unit_controls as controls
from scripts import report_cn_unit_months as months
from scripts import report_cn_unit_annuals as annual
from scripts.cn_comparative_validation import ROLES
from scripts.report_cn_correction_evidence import amount


def pages(*, scale="\u5343\u5143", unit=None, duration="2019\u5e741-3\u6708", issuer="\u7532\u4e59\u80a1\u4efd\u6709\u9650\u516c\u53f8", minus="-", change=0,
          period="20190331", shift=0, split=False, joined=False, dollars=False, note=None, parent=None,
          add=False, columns=None, duplicate=False):
    width = 4 if period.endswith("0930") else 2
    labels = list(next(units.original.headers(period)))
    if columns:
        labels = columns
    offsets = [220, 440] if width == 2 else [210, 345, 485, 620]

    def cells(numbers):
        parts = numbers * (2 if width == 4 else 1)
        return list(zip(offsets, parts, strict=True))

    def formatted(n):
        s = f"{abs(n):,}" + (".00" if dollars else "")
        return s if n >= 0 else "(" + s + ")" if minus == "(" else minus + s

    company = "\u7f16\u5236\u5355\u4f4d:" + issuer if issuer else ""
    units_line = unit if unit is not None else "\u5355\u4f4d:" + scale + "\u5e01\u79cd:\u4eba\u6c11\u5e01"
    title = [[(40, "\u5408\u5e76\u5229\u6da6\u8868")], [(40, duration)], [(40, company + units_line)],
             [(40, labels[0]), *zip(offsets, labels[1:], strict=True)], [(40, "\u4e00\u3001\u8425\u4e1a\u603b\u6536\u5165")]]
    own = [(40, "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"), *cells(parent or [formatted(1000), formatted(-20)])]
    body = [[(40, "\u4e94\u3001\u51c0\u5229\u6da6"), *cells([formatted(1100 + change), formatted(-22)])], own,
            [(40, "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca"), *cells([formatted(100), formatted(-2)])]]
    if add:
        body.insert(2, [(40, "-")])
    if duplicate:
        body.append(own)
    if note:
        title.insert(3, [(40, note)])
    points = {}
    for pg, sequence in enumerate((title, body), 3):
        a, b = [], []
        for i, row in enumerate(sequence):
            y = 598 - 24*i
            for x, text in row:
                a.extend([[x+5*k, y+3, c] for k, c in enumerate(text)])
                if joined and pg == 4 and x == offsets[-1]:
                    b[-1][2] += text
                elif split and pg == 4 and x == offsets[0]:
                    b.extend([[x, y, text[:2]], [x+10+shift, y, text[2:]]])
                else:
                    b.append([x + (shift if pg == 4 and x == offsets[0] else 0), y, text])
        points[pg] = dict(pdfium=a, pypdf=b)
    return points


@pytest.mark.parametrize(("scale", "dollars", "multiplier"), [
    ("\u5143", False, 100), ("\u5143", True, 1), ("\u5343\u5143", False, 100000), ("\u5343\u5143", True, 1000),
    ("\u4e07\u5143", True, 10000), ("\u4e07\u5143", False, 1000000), ("\u767e\u4e07\u5143", False, 100000000),
])
@pytest.mark.parametrize("minus", ["-", "("])
def test_units_are_literal_and_keep_the_display_step(scale, dollars, multiplier, minus):
    data = pages(scale=scale, dollars=dollars, minus=minus)
    found = units.check(data, "20190331", "currency" if scale == "\u5143" else "scaled")
    assert found["step_fen"] == multiplier
    assert found["result"] == ("exact" if multiplier == 1 else "coarse")
    assert found["issuer"] == units.pin("\u7532\u4e59\u80a1\u4efd\u6709\u9650\u516c\u53f8")
    assert found["printed"] == [amount(1000*units.SCALES[scale]*100), amount(-20*units.SCALES[scale]*100)]


@pytest.mark.parametrize("opts", [
    {"unit": "\u5355\u4f4d:\u5343\u5143"}, {"unit": "\u5355\u4f4d:\u5343\u5143\u5e01\u79cd:\u7f8e\u5143"}, {"duration": "2018\u5e741-3\u6708"},
    {"duration": "2019\u5e747-9\u6708"}, {"unit": "\u5355\u4f4d:\u4ebf\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01"}, {"note": "\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143"},
    {"note": "\u6a21\u62df\u5408\u5e76\u62a5\u8868"}, {"columns": ["\u9879\u76ee", "\u4e0a\u671f\u91d1\u989d", "\u672c\u671f\u91d1\u989d"]}, {"minus": "\u2212"},
    {"minus": "+"}, {"change": 1}, {"duplicate": True}, {"joined": True}, {"add": True},
    {"parent": ["1,000", "-20.00"]}, {"parent": ["1,000", "-020"]}, {"parent": ["1,000", "(20"]},
    {"parent": ["1,000", ""]}, {"issuer": "\u7532\u5355\u4f4d:"}, {"shift": 6}, {"shift": -6, "split": True},
])
def test_reject_partial_ambiguous_and_detached_fields(opts):
    finding = units.check(pages(**opts), "20190331", "scaled")
    assert finding["result"] not in {"exact", "coarse"}
    assert "printed" not in finding


@pytest.mark.parametrize("s", ["-0", "(0)", "0.0", "3.000", "3,54", "2,000,00", "(-1)", "2%",
                                 "+1", "1 000", "1.01%", ".00", "1,234.56-", "1,234.567", "-0.00"])
def test_noncanonical_numbers(s):
    assert units.number(s) is None


def test_plain_units_and_printed_zeros_remain_literal():
    assert units.number("1") == (1, 0)
    assert units.number("0.00") == (0, 2)


def test_split_text_run_verifies_each_first_glyph():
    for n in (0, 5):
        r = units.check(pages(split=True, shift=n), "20190331", "scaled")
        assert r["result"] == "coarse"
    assert units.check(pages(scale="\u5143"), "20190331", "scaled")["result"] == "scale_conflict"
    assert units.check(pages(), "20190331", "currency")["result"] == "scale_conflict"


def test_mixed_quarters_and_partial_assessments_are_blocked():
    point = pages(period="20190930", duration="2019\u5e741-9\u6708")
    result = units.check(point, "20190930", "scaled")
    assert result["columns"] == 4 and result["step_fen"] == 100000
    point[4]["pypdf"] = []
    assert "printed" not in units.check(point, "20190930", "scaled")
    with pytest.raises(DataQualityError):
        units.check(point, "20190930", "unrelated")


def test_mixed_precision_or_missing_quarters_cannot_balance():
    fields = [dict(values=[10, -5, 12, 2], decimals=0), dict(values=[9, -4, 10, 1], decimals=0),
              dict(values=[1, -1, 2, 1], decimals=0)]
    assert units.accounting(fields, 1)["step_fen"] == 100
    fields[2]["decimals"] = 2
    assert units.accounting(fields, 1) == "precision"
    fields[2]["decimals"] = 0
    fields[2]["values"][1] = 0
    result = units.accounting(fields, 1)
    assert result["result"] == "allocation" and result["residual"] == [False, True, False, False]
    fields[2]["values"].pop()
    assert units.accounting(fields, 1) == "columns"


def test_original_restrictions_and_scale_both_veto_a_field(monkeypatch):
    position = units.check(pages(), "20190331", "scaled")
    row = dict(complete=True, pages=12, period="20190331")
    paper = dict(complete=True, period=row["period"], source_record=units.pin(row))
    monkeypatch.setattr(controls, "exclusions", lambda *args: dict(pair=position["printed"], status="clear"))
    r = controls.precision(row, paper, position, None)
    assert r["status"] == "coarse" and not r["pair"]
    for change in (dict(precision=2), dict(result="exact"), dict(residual=[False, True]), dict(title=5)):
        with pytest.raises(DataQualityError):
            controls.precision(row, paper, dict(position, **change), None)
    with pytest.raises(DataQualityError):
        months.apply([[], [], {}, {}, {}], {"p": dict(r, pair=r["printed"], result="coarse")})


def test_coarse_equality_preserves_roles_and_cannot_enter_months():
    case = ["s", "20190731", "p", "all_sole",
            {k: ["20190331", "20190420", "before" if k == "comparison" else "now", "sole", ["p"]]
             for k in ROLES}]
    observation = dict(symbol=case[0], cutoff=case[1], source=units.pin(case),
                       roles={k: dict(exact=dict(paths=["p"] if k in ("comparison", "current") else [])) for k in ROLES})
    record = dict(result="coarse", status="coarse", period="20190331", original="source", step_fen=100,
                  printed=["now", "before"], pair=None, reasons=[])
    papers = {"p": dict(source_record="source", stamp="20190420")}
    dataset = ([observation], [case], papers, {}, {})
    checked = months.displayed(dataset, {"p": record})
    assert months.aggregate(checked)["equal"] == 2
    assert months.aggregate(checked)["histories"] == 1
    assert months.apply(dataset, {"p": record}) == (papers, {}, set())
    disputed = deepcopy(record)
    disputed["printed"][1] = "other"
    assert months.aggregate(months.displayed(dataset, {"p": disputed}))["other"] == 1
    with pytest.raises(DataQualityError):
        months.displayed(dataset, {"p": dict(record, step_fen=1)})
    with pytest.raises(DataQualityError):
        months.displayed(dataset, {"p": dict(record, original="another")})


def test_short_panel_retains_adjusted_label_and_rejects_other_currency():
    def row(s):
        return dict(text=s, runs=[[0, s]], page=6)
    head = dict(text="".join(annual.QUARTERS), runs=list(zip(range(10, 50, 10), annual.QUARTERS)), page=6)
    grid = [row("\u516b\u3001\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6307\u6807"), row("\u5355\u4f4d:\u5143"), head, row("sales"), row("owner"),
            row("\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664"), row("adjusted"), row("\u975e\u7ecf\u5e38\u6027\u635f\u76ca\u7684\u51c0\u5229\u6da6")]
    assert annual.panel(grid, 6, False)[0]["left"] == 0
    with pytest.raises(DataQualityError):
        annual.panel(grid[:-1], 6, False)
    for idx, text in ((1, "\u5355\u4f4d:\u4e07\u5143"), (7, "\u7ecf\u8425\u6d3b\u52a8")):
        changed = list(grid)
        changed[idx] = row(text)
        with pytest.raises(DataQualityError):
            annual.panel(changed, 6, False)
