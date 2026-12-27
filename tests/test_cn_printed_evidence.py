"""Evidence for one role cannot compensate for a different unresolved original."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_printed_evidence import project


def test_all_related_papers_must_be_supported_without_changing_cohort():
    earlier = dict(code="A", cutoff="20171231", normal=False, pending=["x", "y"], reasons=["first", "second"])
    data = dict(code="A", cutoff="20171231", normal=False, paths=["x", "y", "z"], reasons=["second"],
                prior=False, now=False)
    updated = project([data], [earlier], {"x"})
    assert updated[0]["pending"] == ["y"] and updated[0]["reasons"] == ["second"]
    with pytest.raises(DataQualityError):
        project([dict(data, now=True)], [earlier], {"x"})
    with pytest.raises(DataQualityError):
        project([dict(data, normal=True)], [earlier], set())
    assert not project([dict(data, now=True)], [earlier], {"x", "y"})
    assert earlier["pending"] == ["x", "y"]


def test_prior_support_and_complete_set_required():
    with pytest.raises(DataQualityError):
        project([dict(prior=True, now=False)], [], set())
    with pytest.raises(DataQualityError):
        project([], [dict(code="A", cutoff="Q")], set())
