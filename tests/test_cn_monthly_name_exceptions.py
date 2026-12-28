from datetime import date

import pytest

from deepstock.data.store import DataQualityError


from scripts.report_cn_monthly_name_exceptions import (
    FOLDER, STOCK, SUBJECTS, duplicates, params, pin, requests, row_info,
)


def test_exact_issuer_scope_omits_rows_previously_queried():
    result = requests()
    assert len(result) == len({r[0] for r in result}) == 11
    assert len(SUBJECTS) == 13
    assert set(x for x, *_ in SUBJECTS)-{r[0] for r in result} == {"002611", "002705"}
    assert result[-1] == (STOCK, "9900021962", "2018-02-12", "2018-02-27")
    assert all((date.fromisoformat(b)-date.fromisoformat(a)).days == 12 for _, _, a, b in result[:-1])


def test_prior_query_check_excludes_only_own_folder(tmp_path):
    c, org, first, last = requests()[0]
    name = pin(params("", first, last, 1, c+","+org))+".json"
    local = tmp_path/"cn-search"/FOLDER/"directory"
    local.mkdir(parents=True)
    (local/name).write_bytes(b"{}")
    assert not duplicates(tmp_path)
    earlier = tmp_path/"cn-evidence"/"directory"
    earlier.mkdir(parents=True)
    (earlier/name).write_bytes(b"{}")
    assert duplicates(tmp_path) == [earlier/name]


def record():
    return ["601313", "finalpage/2012-01-13/60439343.PDF", "label", 1326407520000, 319, "9900021962"]


def test_earlier_disclosure_keeps_original_identifier():
    row = record()
    evidence = row_info(row, STOCK, row[-1], "2012-01-04", "2012-01-16")
    assert evidence["code"] == "601313" and evidence["day"] == "20120113"


@pytest.mark.parametrize("index,wrong", [(0, "601311"), (1, "other"), (3, 0), (4, -1), (4, True), (5, "other")])
def test_other_issuer_day_and_resource_rejected(index, wrong):
    row = record()
    row[index] = wrong
    with pytest.raises(DataQualityError):
        row_info(row, STOCK, "9900021962", "2012-01-04", "2012-01-16")


def test_history_exception_cannot_be_applied_to_other_stock():
    row = record()
    with pytest.raises(DataQualityError):
        row_info(row, "002611", row[-1], "2012-01-04", "2012-01-16")
