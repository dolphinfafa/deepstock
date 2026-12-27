"""Controls for independent C1 income statement location and amount diagnostics."""
import gzip
import json
from types import SimpleNamespace

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_comparative_flow as flow
from scripts import cn_comparative_scope as source
from scripts import report_cn_comparative_positions as audit


GROUP = "\u5408\u5e76\u5229\u6da6\u8868"
SOLO = "\u6bcd\u516c\u53f8\u5229\u6da6\u8868"
OWNER = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"
LABEL = OWNER + "-1,100.99230.02"
FIRST = flow.amount(-110099)
SECOND = flow.amount(23002)


def test_raw_caption_after_the_owner_row_is_not_its_physical_title():
    old = source.evidence([GROUP, "\u9879\u76ee\u672c\u671f\u91d1\u989d\n\n" + LABEL + "\n" + SOLO], 2, 2, blank_removed=True)
    assert old["inherited"] and old["scope"] == "consolidated" and old["caution"]
    assert set(old["flags"]) == {"inherited", "new_statement", "late_solo_inherited"}
    actual = flow.inspect({1: [GROUP], 2: [SOLO, LABEL]}, 2)
    continued = flow.inspect({1: [GROUP], 2: [LABEL, SOLO]}, 2)
    assert actual["result"] == "solo" and continued["result"] == "consolidated"
    assert continued["page"] == 1 and continued["later_solo"] == [1]
    assert flow.compare(actual, continued) == "disagree"


def test_no_fallback_after_another_table_or_after_three_pages():
    assert flow.inspect({3: [LABEL]}, 3)["result"] == "earlier_page"
    assert flow.inspect({1: [GROUP], 2: [], 3: [], 4: [LABEL]}, 4)["result"] == "no_heading"
    assert flow.inspect({1: [GROUP], 2: ["\u6bcd\u516c\u53f8\u73b0\u91d1\u6d41\u91cf\u8868", LABEL]}, 2)["result"] == "other"
    assert flow.inspect({1: ["\u5229\u6da6\u8868", LABEL]}, 1)["result"] == "unknown"
    assert flow.inspect({1: [GROUP, LABEL, LABEL]}, 1)["result"] == "multiple_rows"
    assert flow.inspect({1: ["\u4e00\u3001\u5408\u5e76\u5229\u6da6\u8868", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u7efc\u5408\u6536\u76ca\u603b\u989d"]}, 1)["result"] == "no_row"
    with pytest.raises(DataQualityError):
        source.evidence(["", "x"], 2, 2, blank_removed=False)


def test_split_label_cannot_reuse_an_earlier_attribution_caption_or_cross_an_amount():
    assert flow.owner_rows(["\u6309\u6240\u6709\u6743\u5f52\u5c5e\u5206\u7c7b", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709", "1,111.00-2,222.00", "\u8005\u7684\u51c0\u5229\u6da6"]) == [[1, 3]]
    assert flow.owner_rows(["\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8", "1,111.00", "2,222.00", "\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"]) == []
    assert flow.owner_rows(["\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8", "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca", "\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"]) == []
    assert flow.owner_rows(["\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca\u7684\u51c0\u5229\u6da6"]) == []


def test_annual_positions_use_real_blank_lines_and_never_one_sided_agreement():
    data = {"pages": {k: [GROUP + "\n\n" + LABEL] for k in source.READERS}}
    row = {k: {"cells": [[1, 3, "statement", FIRST]]} for k in source.READERS}
    row.update(common=[[1, "statement", FIRST]], physical=None)
    checked = source.examine(row, data)
    assert len(checked) == 2 and all(r["shared"] and r["scope"] == "consolidated" for r in checked)
    row["pypdf"]["cells"] = []
    with pytest.raises(DataQualityError):
        source.examine(row, data)
    row["pdfium"]["cells"][0][-1] = "fake"
    with pytest.raises(DataQualityError):
        list(source.positions(row))


def test_one_caption_with_synthetic_bold_runs_and_a_second_issuer():
    assert flow.explicit("3\u3001\u3001\u3001\u3001" + GROUP * 4, "pypdf") == GROUP
    assert flow.explicit(GROUP * 2, "pdfium") is None
    assert flow.explicit(GROUP + SOLO, "pypdf") is None
    assert flow.explicit("3\u3001" + GROUP + "\u5355\u4f4d:\u5143", "pdfium") == GROUP
    assert flow.explicit(SOLO, "pypdf") is None


@pytest.mark.parametrize("bad", ["--1,100.99230.02", "(1,100.99)230.02", "1,100.99-230.02%", "1,100.9-230.02",
                                 "1,100.99230.02-", "1,100.99-2,30.02", "1,100.99", "1,100.99230.0234.55"])
def test_ambiguous_numbers_supply_no_role(bad):
    assert flow.literals([OWNER + bad]) == []


def test_pairs_come_from_headings_before_any_numeric_comparison():
    assert flow.literals([LABEL]) == [FIRST, SECOND]
    assert flow.literals([LABEL, LABEL]) == []
    assert flow.roles("\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d\u672c\u671f7-9\u6708\u4e0a\u671f7-9\u6708", "group", 4) == [0, 1]
    assert flow.roles("\u5408\u5e76\u6bcd\u516c\u53f8\u5408\u5e76\u6bcd\u516c\u53f8", "mixed", 4) == [0, 2]
    assert flow.roles("".join(flow.PAIRED), "group", 4) == [2, 3]
    assert flow.roles("\u9879\u76ee\u91d1\u989d", "group", 4) == []
    assert flow.roles("\u9879\u76ee", "mixed", 2) == []
    assert flow.roles("\u6bcd\u516c\u53f8\u5229\u6da6\u8868", "group", 2) == []


def test_mixed_company_date_grid_requires_four_dates():
    title = "\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868(2010\u5e741-9\u6708)"
    two = "2010\u5e741-9\u67082009\u5e741-9\u6708"
    header = "\u5408\u5e76\u6bcd\u516c\u53f8\u9879\u76ee" + two * 2
    assert flow.by_company(title, header, "20100930")
    for bad in (header.replace("\u5408\u5e76\u6bcd\u516c\u53f8", "\u6bcd\u516c\u53f8\u5408\u5e76"), header[:-1], header.replace("2009", "2010")):
        assert not flow.by_company(title, bad, "20100930")
    assert not flow.by_company(title, header, "20100630")


def test_multiline_headings_cannot_cut_a_text_run_or_change_column_order():
    table = flow.PAIRED
    rows = [("", [(i * 90, c[:2]) for i, c in enumerate(table)]),
            ("", [(i * 90, c[2:]) for i, c in enumerate(table)])]
    assert flow.exact_columns(rows, table)
    swapped = [table[0], table[1], table[2], table[4], table[3]]
    assert not flow.exact_columns(rows, swapped)
    assert not flow.exact_columns([("", [(15, "".join(table))])], table)
    assert not flow.exact_columns([("", [(0, s) for s in table])], table)
    assert not flow.exact_columns(rows + [("", [(450, "X")])], table)


def test_shared_consensus_requires_both_engines_and_signed_order():
    claims = [dict(shared=True, caution=False, values=[FIRST, SECOND, None])]
    view = dict(values=[FIRST, SECOND], page=10, title=source.pin(GROUP), roles=[0, 1], kind="group", repeated=False)
    def verify(companion):
        return flow.qualify([view, companion], claims, "20100930")["amounts"]

    assert verify(dict(view)) == "same"
    assert verify(dict(view, values=[SECOND, FIRST])) == "disagree"
    assert verify(dict(view, page=11)) == "unverified"
    assert verify(dict(view, roles=[])) == "unclear"
    assert verify(None) == "unverified"
    claims[0]["values"] = [SECOND, FIRST, None]
    assert verify(dict(view)) == "mismatch"


def test_scope_and_stricter_amount_filters_are_nested():
    doc = dict(observations=[
        [3, True, False, "unknown", None, False, "no_scope"],
        [7, True, False, "consolidated", "group", False, "same"],
        [8, False, False, "unknown", None, False, "unshared"],
        [9, True, True, "consolidated", "group", False, "mismatch"],
        [10, False, True, "solo", None, False, "company_only"],
    ])
    assert audit.controls(doc) == ([3, 10], [3, 9, 10])
    doc["observations"][0][-1] = "new_status"
    with pytest.raises(DataQualityError):
        audit.controls(doc)
    with pytest.raises(DataQualityError):
        audit.combine({"path": {}}, {})


def test_page_cache_uses_source_build_and_full_content(tmp_path, monkeypatch):
    source_file = tmp_path / "sample.pdf"
    source_file.write_bytes(b"synthetic")
    key = flow.digest(source_file)
    points = {n: [(30, 21, GROUP)] for n in source.READERS}
    monkeypatch.setattr(flow.shutil, "disk_usage", lambda folder: SimpleNamespace(free=13 * 2**30))
    monkeypatch.setattr(flow, "page_chars", lambda *args, **kwargs: points)
    held = flow.coordinate(source_file, key, 3, tmp_path)
    assert flow.coordinate(source_file, key, 3, tmp_path, refresh=True) == held
    points["pypdf"][0] = (31, 20, SOLO)
    with pytest.raises(DataQualityError):
        flow.coordinate(source_file, key, 3, tmp_path, refresh=True)
    target = tmp_path / key / "3.json.gz"
    body = json.loads(gzip.decompress(target.read_bytes()))
    body["page"] = 2
    target.write_bytes(gzip.compress(json.dumps(body).encode()))
    with pytest.raises(DataQualityError):
        flow.coordinate(source_file, key, 3, tmp_path)
    with pytest.raises(DataQualityError):
        flow.coordinate(source_file, "../elsewhere", 2, tmp_path)
    monkeypatch.setattr(flow.shutil, "disk_usage", lambda folder: SimpleNamespace(free=12 * 2**30))
    with pytest.raises(DataQualityError):
        flow.coordinate(source_file, key, 4, tmp_path)
