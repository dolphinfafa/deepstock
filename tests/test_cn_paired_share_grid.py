"""A printed table may extend across pages. Preserve headers and competing regions."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_paired_share_grid import choose, stats


def scope(**extras):
    return dict(dict(class_table=[], same_page=[], movement=[], begin_end=[]), **extras)


def test_physical_regions_merge_and_stop_at_the_actual_end():
    plan = scope(movement=[[1, 2], [2, 2]], begin_end=[[7, 9]], class_table=[2], same_page=[14])
    assert choose(plan, 14) == [1, 2, 3, 6, 7, 8, 9, 10, 13, 14]
    assert choose(scope(), 1) == []
    assert choose(scope(same_page=[1]), 1) == [1]
    for entry in (scope(class_table=[0]), scope(begin_end=[[1, 4]]), scope(movement=[[2, 1]])):
        with pytest.raises(DataQualityError):
            choose(entry, 10)


def test_empty_and_one_engine_views_count_as_pages_without_agreement():
    packet = dict(records={"a": dict(pages={"1": dict(sizes=[0, 5]), "2": dict(sizes=[0, 0])})})
    assert stats(packet) == dict(files=1, pages=2, native={0: 1, 1: 1})
