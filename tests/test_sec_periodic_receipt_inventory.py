import pytest

from deepstock.data.store import DataQualityError

from scripts import report_sec_periodic_receipt_inventory as study


def filing():
    return dict(older=["a"], report="b", status="one", cik=7, form="10-K", linked=False, first=2)


@pytest.mark.parametrize("keys,label", [([], "neither"), (["a"], "only_earlier"),
                                        (["b"], "only_current"), (["a", "b"], "complete")])
def test_keep_roles_even_with_a_single_copy(keys, label):
    row = study.pair(filing(), {k: dict(source="existing") for k in keys})
    assert row["status"] == label and set(row["need"]) == {"a", "b"}-set(keys)
    assert study.profile([row])["candidate_files"] == 2-len(keys)


def test_no_comparator_is_not_a_missing_pair():
    row = study.pair(dict(filing(), older=[], status="none"), {})
    profile = study.profile([row])
    assert profile["candidate_files"] == 0 and profile["all_missing"] == 1 and row["status"] == "no_comparator"


def test_original_preservation():
    entry = dict(filing(), linked=True)
    right = dict(source=study.OUTPUT.name)
    assert study.pair(entry, {"a": right, "b": right})["status"] == "complete"
    for wrong in [{}, {"a": right}, {"a": right, "b": dict(source="other")}]:
        with pytest.raises(DataQualityError):
            study.pair(entry, wrong)
    with pytest.raises(DataQualityError):
        study.pair(dict(entry, older=["a", "c"]), {})


def test_shared_and_changed_originals():
    one = dict(form="10-K", period="2023-12-31", cik=1, accession="a", url="example",
               accepted="2024-01-15T14:21:00+00:00", filed="2024-01-15")
    doc = dict(report=study.pin(one), older=[], status="none", cik=1, accession="a")
    catalog = {1: {"a": one}}
    assert study.entries(dict(records=[doc]), catalog) == {study.pin(one): one}
    for bad in [[doc, doc], [dict(doc, report="other")], [dict(doc, older=["not_a_real_pair"])]]:
        with pytest.raises(DataQualityError):
            study.entries(dict(records=bad), catalog)
