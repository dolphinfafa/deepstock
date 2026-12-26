"""Keep the reported ownership discrepancy separate from the later change to nonrecurring items."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_allocation_notices as extra


def mock_table(total="10.00", owner="8.00", minority="2.00"):
    return ("\u4e94\u3001\u51c0\u5229\u6da6" + extra.SUFFIX + total + "-6.00(\u4e00)\u6309\u7ecf\u8425\u6301\u7eed\u6027\u5206\u7c7b"
            "1.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6" + extra.SUFFIX + owner + "-3.00"
            "2.\u5c11\u6570\u80a1\u4e1c\u635f\u76ca" + extra.SUFFIX + minority + "-3.00\u516d\u3001\u5176\u4ed6\u7efc\u5408\u6536\u76ca")


def test_owner_and_minority_signs_and_row_counts_are_not_interchangeable():
    assert extra.statements(mock_table(), 2) == [[1000, 800, 200], [-600, -300, -300]]
    for text in [mock_table(owner="8.01"), mock_table(minority="-2.00"), mock_table(total="10.000"),
                 mock_table() * 2, mock_table().replace("\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c", "\u80a1\u4e1c")]:
        with pytest.raises(DataQualityError):
            extra.statements(text, 2)
    with pytest.raises(DataQualityError):
        extra.statements(mock_table(), 3)


def test_per_share_reading_requires_all_signed_four_place_amounts_and_both_rows():
    block = "0.20110.09210.1408-0.2078"
    text = "\u57fa\u672c\u6bcf\u80a1\u6536\u76ca(\u5143/\u80a1)" + block + "(\u4e8c)\u7a00\u91ca\u6bcf\u80a1\u6536\u76ca(\u5143/\u80a1)" + block
    assert extra.per_share(text) == [2011, 921, 1408, -2078]
    for bad in (text.replace("0.1408", "0.140", 1), text.replace("-0.2078", "0.2078", 1),
                text * 2, text + "0", text.split("(\u4e8c)")[0]):
        with pytest.raises(DataQualityError):
            extra.per_share(bad)


def disclosure():
    year = [-21586182275, -16995391309, -4590790966]
    parts = [-3547259020, -4625285087, -2793190870, -6029656332]
    half = [[-3929478457, -3184743905, -744734552], [-10286294101, -8172544107, -2113749994]]
    initial = [[-3991063922, -2793190870, -1197873052], [-5421861576, -4437660940, -984200636],
               [-14277358023, -10965734977, -3311623046], [-15764566823, -12393459515, -3371107308]]
    later = [[10170099264, 10613912215, -443812951], [-3991063922, 4860921061, -8851984983],
             [6240620807, 7429168310, -1188547503], [-14277358023, -3311623046, -10965734977]]
    prior = (initial, [-529, -841, -2078, -2348])
    current = (later, [2011, 921, 1408, -2078])
    return year, half, parts, prior, current, deepcopy(current)


def test_both_versions_and_the_annual_control_are_retained():
    observation = extra.allocation(*disclosure())
    assert observation["diff"] == 7654111931
    assert observation["eps"] == [[-529, 921, -2078, -627], [-529, 921, -2078, -2078]]
    assert observation["first"][1:] == observation["later"][2:0:-1]


@pytest.mark.parametrize("path", [(1, 1, 1), (2, 2), (3, 0, 2, 2), (4, 1, 3), (5, 0, 3, 1)])
def test_inconsistent_periods_and_one_fen_changes_are_not_repaired(path):
    args = disclosure()
    item = args
    for pos in path[:-1]:
        item = item[pos]
    item[path[-1]] += 1
    with pytest.raises(DataQualityError):
        extra.allocation(*args)
