"""The dividend base, treasury balance and earlier issued quantity have separate roles."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_paired_distributions import checked_pages, custody, distribution, read


def test_exact_amounts_and_subtraction_are_required():
    sentence = ("\u516c\u53f8\u4ee52019\u5e74\u672b\u603b\u80a1\u672c1,200,000\u80a1\u6263\u51cf\u4e0d\u53c2\u4e0e\u5229\u6da6\u5206\u914d\u7684\u56de\u8d2d\u80a1\u4efd20,000\u80a1,\u53731,180,000\u80a1\u4e3a\u57fa\u6570"
                "\u672c\u6b21\u5229\u6da6\u5206\u914d\u4e0d\u8fdb\u884c\u8d44\u672c\u516c\u79ef\u8f6c\u589e\u80a1\u672c\u548c\u9001\u7ea2\u80a1")
    assert distribution(sentence) == dict(prior_total=1200000, excluded=20000, payable=1180000)
    for changed in (sentence * 2, sentence.replace("1,180", "1,181"), sentence.replace("2019", "2018"),
                    sentence.replace("1,200", "1,20"), sentence.replace("\u9001\u7ea2\u80a1", "")):
        with pytest.raises(DataQualityError):
            distribution(changed)


def test_a_custody_line_is_not_registered_capital():
    history = "\u4eba\u6c11\u5e01\u666e\u901a\u80a1(A\u80a1)20\u4e07\u80a1(\u6bcf\u80a1\u9762\u503c1\u5143,\u672c\u516c\u53f8\u6ce8\u518c\u8d44\u672c\u4e3a1,000.00\u4e07\u5143"
    row = "\u516c\u53f8\u56de\u8d2d\u4e13\u7528\u8bc1\u5238\u8d26\u623712,300\u4eba\u6c11\u5e01\u666e\u901a\u80a112,300"
    assert custody(row, history) == (12300, 10000000, 2)
    for page, section in ((row.replace("12,300", "12,301", 1), history),
                          (row, history.replace("\u4e07\u5143", "\u5143")), (row, history.replace("1\u5143", "2\u5143"))):
        with pytest.raises(DataQualityError):
            custody(page, section)


def test_registration_does_not_establish_share_capital():
    notice = "\u53c2\u80a1\u5b50\u516c\u53f8\u5de5\u5546\u6ce8\u518c\u767b\u8bb0\u6ce8\u518c\u8d44\u672c:(\u4eba\u6c11\u5e01)\u4f0d\u4edf\u4e07\u5143\u7ecf\u8425\u8303\u56f4"
    assert read("002357", "62616045", [notice]) == {}
    with pytest.raises(DataQualityError):
        read("002357", "62616045", [notice.replace("\u5b50\u516c\u53f8", "")])


def test_agreement_on_the_text_and_the_issuer_is_required():
    data = dict(issues=dict(pdfium=[], pypdf=[]), pages=dict(pdfium=["601126", "report"], pypdf=["601126", "report"]))
    assert checked_pages(data, "601126", [2]) == ["report"]
    with pytest.raises(DataQualityError):
        checked_pages(data, "601127", [2])
    data["pages"]["pypdf"][1] = "difference"
    with pytest.raises(DataQualityError):
        checked_pages(data, "601126", [2])
