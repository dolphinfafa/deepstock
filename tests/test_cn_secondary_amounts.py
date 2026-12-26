"""OCR is supporting material only. Never correct signs or digits to make a match."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_document_ocr as render
from scripts import report_cn_secondary_amounts as scan
from scripts.report_cn_correction_evidence import amount


def word(x, text, score=91, width=32, y=12):
    return [x, y, width, 16, score, text]


def test_local_tsv_checks_block_order_and_boxes():
    header = b"level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
    data = b"5\t1\t1\t1\t1\t1\t20\t16\t38\t12\t91.2\t-1,234.50\n"
    assert render.lines_from_tsv(header + data) == [[[20, 16, 38, 12, 91.2, "-1,234.50"]]]
    for bad in (data + data, data.replace(b"\t91.2\t", b"\t102\t"), data.replace(b"\t38\t", b"\t0\t"), b"5\n"):
        with pytest.raises(DataQualityError):
            render.lines_from_tsv(header + bad)


def test_complete_amount_or_intact_grouped_words_only():
    target = amount(-12345678)
    assert scan.numeric([word(4, "-123456.78")]) == target
    items = [word(5, "-123,"), word(42, "456."), word(79, "78")]
    assert scan.numeric(items) == target
    assert scan.token_rows([items], {target})[0]["flags"] == []
    assert scan.token_rows([items], {amount(12345678)}) == []
    for symbols in (["-123,456.781"], ["-123,456.78%"], ["-123,456", ".78"],
                    ["-123", ",456.78"], ["-123,", "45G.", "78"], ["(", "123,456.78", ")"]):
        assert scan.numeric([word(i * 37, s) for i, s in enumerate(symbols)]) is None


def test_detached_sign_overlap_or_suffix_never_pass_as_clean():
    v = word(40, "9,990.12")
    assert scan.nearby([v, word(4, "-")], [v]) == ["ambiguous_sign"]
    assert scan.nearby([v, word(72, "%")], [v]) == ["ambiguous_suffix"]
    assert scan.nearby([v, word(4, "(", y=55)], [v]) == []
    assert scan.nearby([v, word(43, "7")], [v]) == ["overlap"]
    assert scan.nearby([v], [word(40, "9,990.12", score=70)]) == ["low_confidence", "overlap"]
    parts = [word(10, "1,"), word(12, "234."), word(56, "56")]
    assert scan.token_rows([parts], {amount(123456)})[0]["flags"] == ["overlap"]


def test_rendering_accepts_only_a_bounded_document_map(tmp_path):
    for sets in ({"1": [2, 1]}, {"1": [1, 1]}, {"1": [3]}, {"1": []}, {"2": [1]}):
        with pytest.raises(DataQualityError):
            render.register(tmp_path, {"1.PDF": tmp_path / "absent"}, {"1": 2}, sets, None)
