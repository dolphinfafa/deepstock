"""Position, period and attribution controls for the supplementary September reading."""
from copy import deepcopy

import pytest

from scripts import cn_september_attribution as audit
from scripts import cn_september_lines as grid
from scripts.report_cn_september_attribution import cohort, counts
from scripts.report_cn_correction_evidence import amount, pin


LABEL = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"
NET = "\u4e94\u3001\u51c0\u5229\u6da6(\u51c0\u4e8f\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)"
MINORITY = "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca"
END = "\u516d\u3001\u6bcf\u80a1\u6536\u76ca:"
REVENUE = "\u4e00\u3001\u8425\u4e1a\u603b\u6536\u5165"
HEAD = "".join(grid.HEADER)
NAME = "\u4e0a\u6d77\u793a\u4f8b\u80a1\u4efd\u6709\u9650\u516c\u53f8"
REPORT = "2013\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u5408\u5e76\u5229\u6da6\u8868\u7f16\u5236\u5355\u4f4d:" + NAME + "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01" + HEAD + REVENUE
TOTALS = ["-123.45", "1,001", "4567.8", "-2,000.00"]
PARENT = ["-128.45", "1,003", "4564.8", "-2,009.00"]
SMALL = ["5.00", "-2", "3", "9.00"]
BLANK = [""] * 4


def sheet(lines, y=180):
    edges = [58, 166, 254, 347, 440, 533]
    data = dict(rotation=0, bars=[], glyphs=[], runs=[])
    for values in lines:
        data["bars"].extend([x, y - 20, y] for x in edges)
        data["glyphs"].extend([x + 2 + 3*i, y-8, c] for x, word in zip(edges, values)
                              for i, c in enumerate(word))
        data["runs"].append([edges[0]+2, y-10, " ".join(values)])
        y -= 21
    return data


def table():
    return [grid.HEADER, [REVENUE, *TOTALS], [NET, *TOTALS], [LABEL, *PARENT],
            [MINORITY, *SMALL], [END, *BLANK]]


def record(status="direct"):
    role = dict(identity=dict(legal=pin(NAME), printed="exact", original="exact", corrected="exact"))
    return dict(complete=True, period="20130930", name=pin(NAME), status=status, pypdf=role, pdfium=role, pages=2,
                common=[], physical=None, conflict=[False])


def test_four_independent_columns_restore_signs_scale_and_balance():
    label, evidence = grid.extract(grid.rows(sheet(table()), 7), [])
    assert label == "matched" and evidence["positions"][1]["location"][:2] == [7, 4]
    assert evidence["tokens"] == [TOTALS, PARENT, SMALL]
    result = audit.arithmetic(evidence["tokens"], 1000)
    assert result["balanced"] == [True] * 4
    assert result["precision"][1] == [2, 0, 1, 2]
    assert result["amounts"][1] == list(map(amount, [-12845000, 100300000, 456480000, -200900000]))
    assert audit.original(record()) == "missing"
    unchanged = record()
    nv, prior = result["amounts"][1][2:]
    unchanged["common"] = [[1, "explicit_before_first", nv, prior, amount(100)]]
    assert audit.original(unchanged) == "paired"
    assert audit.compare(unchanged, result)["common"]
    changed = deepcopy(unchanged)
    changed["common"][0][3:] = [amount(100), prior]
    assert audit.compare(changed, result)["prior_conflict"] and audit.compare(changed, result)["before"]
    assert cohort("additional", 6655, record()) == "design"
    assert cohort("additional", 6656, record()) == "later"
    assert cohort("additional", 12, changed) == "earlier_control"
    assert cohort("server", 12, record()) == "server"


@pytest.mark.parametrize("column", range(4))
def test_every_column_is_a_hard_accounting_check(column):
    values = deepcopy([TOTALS, PARENT, SMALL])
    values[2][column] = "0.01"
    out = audit.arithmetic(values, 1)
    assert out["balanced"] == [i != column for i in range(4)]
    values[2][column] = "-0"
    assert audit.arithmetic(values, 1)["negative_zero"]


@pytest.mark.parametrize("bad", ["", "-", "+3", "(3)", "1,23", "0.001", "01", "3%"])
def test_incomplete_nonmonetary_and_split_tokens_are_not_zeros(bad):
    source = table()
    source[4][3] = bad
    assert grid.extract(grid.rows(sheet(source), 1), [])[0] != "matched"


def test_position_sign_and_reading_vetoes():
    data = sheet(table())
    data["runs"][3][2] = data["runs"][3][2].replace("-128.45", "- 128.45")
    assert grid.extract(grid.rows(data, 1), [])[0] == "split"
    data = sheet(table())
    data["runs"][3][2] = data["runs"][3][2].replace("-128.45", "128.45")
    assert grid.extract(grid.rows(data, 1), [])[0] == "runs"
    data = sheet(table())
    data["bars"].pop()
    assert grid.extract(grid.rows(data, 1), [])[0] != "matched"
    data = sheet(table())
    data["rotation"] = 90
    assert not grid.boundaries(data)
    data = sheet(table())
    data["bars"] = [v for v in data["bars"] if v[0] != 254]
    assert not grid.rows(data, 1)
    rows = grid.rows(sheet(table()), 1)
    rows[2]["ranges"][0] += 8
    assert grid.extract(rows, [])[0] == "disjoint"


@pytest.mark.parametrize("first", [True, False])
def test_split_label_requires_facing_pages_contiguous_positions_and_one_numbered_half(first):
    lines = table()
    before = grid.rows(sheet(lines[:3] + [[LABEL[:7], *(PARENT if first else BLANK)]]), 1)
    after = grid.rows(sheet([[LABEL[7:], *(BLANK if first else PARENT)]] + lines[4:], y=745), 2)
    answer, trace = grid.extract(before, after)
    assert answer == "matched" and len(trace["positions"][1]["label"]) == 2
    assert trace["positions"][1]["location"][0] == (1 if first else 2)
    changed = deepcopy(after)
    changed[0]["page"] += 1
    assert grid.extract(before, changed)[0] != "matched"
    changed = deepcopy(after)
    changed[0]["cuts"][2] -= 7
    assert grid.extract(before, changed)[0] != "matched"
    more = grid.rows(sheet([[LABEL[7:], *PARENT]] + lines[4:], y=745), 2)
    bad = grid.rows(sheet(lines[:3] + [[LABEL[:7], *PARENT]]), 1)
    assert grid.extract(bad, more)[0] != "matched"


def test_period_and_scope_must_come_from_the_same_signed_statement():
    assert audit.headers([REPORT])[0][1] == "exact"
    assert audit.headers([REPORT.replace("1-9\u6708", "7-9\u6708")])[0][1] == "only_quarter"
    assert not audit.headers([REPORT.replace("\u5408\u5e76", "\u6bcd\u516c\u53f8")])
    assert audit.headers([REPORT.replace("\u672c\u671f\u91d1\u989d", "\u672c\u671f\u91d1\u989d(\u91cd\u8ff0)")])[0][1] != "exact"
    assert audit.eligibility(REPORT, pin(NAME), "20130930") == ("valid", 1)
    assert audit.eligibility(REPORT, pin(NAME), "20140930")[0] == "year"
    assert audit.eligibility(REPORT, pin(NAME), "20130630")[0] == "year"
    assert audit.eligibility(REPORT.replace("\u4eba\u6c11\u5e01", "\u7f8e\u5143"), pin(NAME), "20130930")[0] == "currency"
    assert audit.eligibility(REPORT, pin(NAME + "x"), "20130930")[0] == "company"
    assert audit.eligibility(REPORT.replace("\u5355\u4f4d:\u5143", "\u5355\u4f4d:\u5343\u5143"), pin(NAME), "20130930") == ("valid", 1000)
    assert audit.scope([REPORT, NET + LABEL + MINORITY + END], 1, 2)
    for text in ("\u6bcd\u516c\u53f8\u5229\u6da6\u8868", "\u73b0\u91d1\u6d41\u91cf\u8868", "\u91cd\u8ff0", "\u8c03\u6574\u524d", "\u8c03\u6574\u540e", NET):
        assert not audit.scope([REPORT, text + NET + LABEL + MINORITY + END], 1, 2)


def test_order_duration_net_and_section_boundaries():
    source = table()
    source[0] = (source[0][0], *reversed(source[0][1:]))
    assert grid.extract(grid.rows(sheet(source), 1), [])[0] == "header"
    for index, value in ((1, "\u9500\u552e\u8d39\u7528"), (2, "\u6bcd\u516c\u53f8\u51c0\u5229\u6da6"), (3, "\u5176\u4ed6\u7efc\u5408\u6536\u76ca"), (4, LABEL), (5, "\u73b0\u91d1\u6d41\u91cf\u8868")):
        source = table()
        source[index][0] = value
        assert grid.extract(grid.rows(sheet(source), 1), [])[0] != "matched"
    assert counts([])["reports"] == 0
