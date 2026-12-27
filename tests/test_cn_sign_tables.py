"""A cumulative heading must survive independently of the expected amounts."""
import pytest

from scripts import cn_sign_tables as script


def line(*words, page=1):
    return dict(text="".join(words), page=page, runs=[(100*i, w) for i, w in enumerate(words)])


def test_split_headings_do_not_treat_quarter_as_annualized():
    rows = [line("3\u3001\u5408\u5e76\u672c\u62a5\u544a\u671f\u5229\u6da6\u8868"), line("5\u3001\u5408\u5e76\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868", page=3)]
    assert [i for i, _ in script.starts(rows, "pdfium", "20190930")] == [0, 1]
    assert script.starts(rows, "pypdf", "20190630") == "titles"
    assert script.starts(rows[::-1], "pypdf", "20190930") == "september_titles"
    assert script.starts(rows + [rows[0]], "pdfium", "20190930") == "september_titles"
    rows[1]["page"] = 1
    assert script.starts(rows, "pdfium", "20190930") == "sequence"


def test_require_separator_or_numbering():
    rows = [line(script.QUARTER), line("\u5408\u5e76\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u5229\u6da6\u8868", page=3)]
    assert script.starts(rows, "pypdf", "20150930") == "no_separator"
    rows.insert(1, line("\u6bcd\u516c\u53f8\u672c\u62a5\u544a\u671f\u5229\u6da6\u8868", page=2))
    assert len(script.starts(rows, "pypdf", "20150930")) == 2


@pytest.mark.parametrize("unit", ["\u5355\u4f4d:\u5343\u5143", "\u7f8e\u5143", "\u5355\u4f4d:\u4eba\u6c11\u5e01\u4e07\u5143", "", "\u4eba\u6c11\u5e01"])
def test_no_guessed_currency_scale(unit):
    rows = [line(unit), line("\u9879\u76ee", "\u672c\u671f\u53d1\u751f\u989d", "\u4e0a\u671f\u53d1\u751f\u989d")]
    assert script.pair_head(rows, "20190930") == "unit_or_date"


def test_cover_is_conditional_and_reversed_headings_blocked():
    rows = [line(script.YUAN), line("\u9879\u76ee", "\u672c\u671f\u53d1\u751f\u989d", "\u4e0a\u671f\u53d1\u751f\u989d")]
    assert script.pair_head(rows, "20190630")["mode"] == "cover"
    assert script.pair_head(rows, "20190930")["mode"] == "split"
    assert script.pair_head([line("2019\u5e741-6\u6708"), *rows], "20190630")["mode"] == "interval"
    rows[-1] = line("\u9879\u76ee", "\u4e0a\u671f\u53d1\u751f\u989d", "\u672c\u671f\u53d1\u751f\u989d")
    assert script.pair_head(rows, "20190930") == "pair_columns"


def test_only_literal_empty_merger_subline(monkeypatch):
    monkeypatch.setattr(script.captions, "positions", lambda rows: "order")
    triple = [dict(line=line("a"), stop=0), dict(line=line("b"), start=2), {}]
    monkeypatch.setattr(script.units, "locate", lambda rows: triple)
    assert script.positions([{}, line(script.MERGER), {}]) == triple
    assert script.positions([{}, line(script.MERGER + "1.00"), {}]) == "order"


def test_conflicting_routes_stay_open(monkeypatch):
    monkeypatch.setattr(script.income, "read", lambda *args: {"status": "period"})
    def answer(pair):
        return dict(result="exact", step_fen=1, residual=[False, False], printed=pair, issuer="x",
                    title=3, page=4, columns=2)

    monkeypatch.setattr(script.units, "check", lambda *args: answer(["a", "b"]))
    monkeypatch.setattr(script.captions, "check", lambda *args: answer(["b", "a"]))
    monkeypatch.setattr(script, "pair", lambda *args: {"result": "unavailable"})
    assert script.readings({}, "20190630")["status"] == "different"
