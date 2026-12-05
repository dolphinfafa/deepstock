"""Verify the collector schedule without touching the native task scheduler."""
from datetime import datetime, timedelta, timezone
from pathlib import PureWindowsPath
import xml.etree.ElementTree as ET

import pytest

from scripts.install_us_event_tasks import NSMAP, TASKS, task_xml, verify


@pytest.mark.parametrize("name", TASKS)
def test_collector_weekday_schedule(name):
    root = PureWindowsPath(r"D:\workspace\deepstock")
    python = PureWindowsPath(r"D:\workspace\conda-envs\deepstock\python.exe")
    now = datetime(2026, 12, 5, 21, tzinfo=timezone(timedelta(hours=8)))
    task = ET.fromstring(task_xml(name, root, python, "S-1-5-21-1", now))
    trigger = task.find("t:Triggers/t:CalendarTrigger", NSMAP)
    start, interval, duration, limit, command = TASKS[name]
    assert trigger.findtext("t:StartBoundary", namespaces=NSMAP) == f"2026-12-07T{start}:00"
    assert trigger.findtext("t:Repetition/t:Interval", namespaces=NSMAP) == interval
    assert trigger.findtext("t:Repetition/t:Duration", namespaces=NSMAP) == duration
    assert task.findtext("t:Settings/t:ExecutionTimeLimit", namespaces=NSMAP) == limit
    assert command in task.findtext("t:Actions/t:Exec/t:Arguments", namespaces=NSMAP)
    verify(task, task)
    changed = ET.fromstring(ET.tostring(task))
    changed.find("t:Settings/t:WakeToRun", NSMAP).text = "false"
    with pytest.raises(ValueError, match="WakeToRun"):
        verify(changed, task)


def test_native_xml_omits_default_values():
    root = PureWindowsPath(r"D:\workspace\deepstock")
    now = datetime(2026, 12, 5, 21, tzinfo=timezone(timedelta(hours=8)))
    expected = ET.fromstring(task_xml("Deepstock_US_Halts", root, root / "python.exe", "S-1-5-21-1", now))
    actual = ET.fromstring(ET.tostring(expected))
    for path, tags in (
        ("t:Triggers/t:CalendarTrigger/t:Repetition", ("StopAtDurationEnd",)),
        ("t:Triggers/t:CalendarTrigger", ("Enabled",)),
        ("t:Principals/t:Principal", ("RunLevel",)),
        ("t:Settings", ("Enabled", "AllowStartOnDemand")),
    ):
        parent = actual.find(path, NSMAP)
        for tag in tags:
            parent.remove(parent.find("t:" + tag, NSMAP))
    verify(actual, expected)
    actual.find("t:Settings", NSMAP).append(ET.Element("{"+NSMAP["t"]+"}Enabled"))
    actual.find("t:Settings/t:Enabled", NSMAP).text = "false"
    with pytest.raises(ValueError, match="Enabled"):
        verify(actual, expected)
