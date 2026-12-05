"""Register the research-only US event collectors on the quantitative PC."""
from __future__ import annotations

import csv
from datetime import datetime, timedelta
import io
import locale
import os
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

from scripts.install_observation_tasks import NS, PYTHON, current_identity, parse_xml
from deepstock.web.config import settings

TASKS = {
    "Deepstock_US_Halts": ("15:55", "PT30M", "PT18H", "PT18H",
                          "scripts.collect_nasdaq_halts --loop --until-et 20:05"),
    "Deepstock_US_SEC": ("17:55", "PT30M", "PT18H", "PT18H",
                        "scripts.collect_sec_disclosures --loop --until-et 22:05"),
    "Deepstock_US_SEC_Index": ("17:25", "PT5M", "PT1H30M", "PT3M",
                              "scripts.collect_sec_disclosures --scheduled-index"),
}
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")
NSMAP = {"t": NS}


def task_xml(name, root, python, sid, now):
    if now.utcoffset() != timedelta(hours=8):
        raise ValueError("China time zone required")
    start_time, interval, duration, limit, command = TASKS[name]
    start = datetime.combine(now.date(), datetime.strptime(start_time, "%H:%M").time())
    while start <= now.replace(tzinfo=None) or start.weekday() >= 5:
        start += timedelta(days=1)

    def add(parent, tag, value=None, **attrs):
        element = ET.SubElement(parent, f"{{{NS}}}{tag}", attrs)
        element.text = value
        return element

    task = ET.Element(f"{{{NS}}}Task", version="1.2")
    trigger = add(add(task, "Triggers"), "CalendarTrigger")
    repetition = add(trigger, "Repetition")
    for key, value in {"Interval": interval, "Duration": duration, "StopAtDurationEnd": "false"}.items():
        add(repetition, key, value)
    add(trigger, "StartBoundary", start.isoformat())
    add(trigger, "Enabled", "true")
    schedule = add(trigger, "ScheduleByWeek")
    add(schedule, "WeeksInterval", "1")
    days = add(schedule, "DaysOfWeek")
    for day in WEEKDAYS:
        add(days, day)
    principal = add(add(task, "Principals"), "Principal", id="Author")
    for key, value in {"UserId": sid, "LogonType": "S4U", "RunLevel": "LeastPrivilege"}.items():
        add(principal, key, value)
    options = add(task, "Settings")
    for key, value in {
        "MultipleInstancesPolicy": "IgnoreNew", "DisallowStartIfOnBatteries": "false",
        "StopIfGoingOnBatteries": "false", "StartWhenAvailable": "true",
        "WakeToRun": "true", "AllowStartOnDemand": "true", "Enabled": "true",
        "ExecutionTimeLimit": limit,
    }.items():
        add(options, key, value)
    action = add(add(task, "Actions", Context="Author"), "Exec")
    log = root / "artifacts/us_sec_events/scheduler" / f"{name}.log"
    add(action, "Command", r"C:\Windows\System32\cmd.exe")
    add(action, "Arguments", f'/d /c ""{python}" -X utf8 -u -m {command} >> "{log}" 2>&1"')
    add(action, "WorkingDirectory", str(root))
    return ET.tostring(task, encoding="utf-16", xml_declaration=True)


def verify(actual, expected):
    """Check all explicitly configured settings, allowing scheduler defaults."""
    defaults = {
        "Triggers/CalendarTrigger/Repetition/StopAtDurationEnd": "false",
        "Triggers/CalendarTrigger/Enabled": "true",
        "Principals/Principal/RunLevel": "LeastPrivilege",
    }
    for path in (
        "Triggers/CalendarTrigger/Repetition/Interval",
        "Triggers/CalendarTrigger/Repetition/Duration",
        "Triggers/CalendarTrigger/Repetition/StopAtDurationEnd",
        "Triggers/CalendarTrigger/Enabled",
        "Triggers/CalendarTrigger/ScheduleByWeek/WeeksInterval",
        "Principals/Principal/UserId", "Principals/Principal/LogonType",
        "Principals/Principal/RunLevel", "Actions/Exec/Command",
        "Actions/Exec/Arguments", "Actions/Exec/WorkingDirectory",
    ):
        xpath = "/".join("t:" + part for part in path.split("/"))
        if actual.findtext(xpath, default=defaults.get(path), namespaces=NSMAP) != expected.findtext(xpath, namespaces=NSMAP):
            raise ValueError(f"Registered task differs at {path}")
    for path in ("Triggers", "Actions", "Principals"):
        if len(actual.find("t:" + path, NSMAP)) != 1:
            raise ValueError(f"Unexpected additional {path}")
    settings_defaults = {f"{{{NS}}}{name}": "true" for name in ("AllowStartOnDemand", "Enabled")}
    for element in expected.find("t:Settings", NSMAP):
        if actual.findtext(f"t:Settings/{element.tag}", default=settings_defaults.get(element.tag), namespaces=NSMAP) != element.text:
            raise ValueError(f"Registered task differs at {element.tag}")
    path = "t:Triggers/t:CalendarTrigger/"
    days = {child.tag for child in actual.find(path + "t:ScheduleByWeek/t:DaysOfWeek", NSMAP)}
    if days != {f"{{{NS}}}{day}" for day in WEEKDAYS}:
        raise ValueError("Registered task has unexpected weekdays")
    for task in (actual, expected):
        boundary = datetime.fromisoformat(task.findtext(path + "t:StartBoundary", namespaces=NSMAP))
        if boundary.tzinfo is not None:
            raise ValueError("Expected local calendar trigger")
    if actual.findtext(path + "t:StartBoundary", namespaces=NSMAP)[11:16] != expected.findtext(path + "t:StartBoundary", namespaces=NSMAP)[11:16]:
        raise ValueError("Registered task has unexpected start time")


def native(*args):
    result = subprocess.run(["schtasks.exe", *args], capture_output=True, stdin=subprocess.DEVNULL)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(locale.getpreferredencoding(False), errors="replace"))
    return result.stdout


def install():
    if os.name != "nt" or not PYTHON.is_file():
        raise ValueError("Dedicated quantitative Windows interpreter required")
    root = settings.project_root
    folder = root / "artifacts/us_sec_events/scheduler"
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.now().astimezone()
    sid = current_identity()[1]
    rows = csv.reader(io.StringIO(native("/Query", "/FO", "CSV", "/NH").decode(locale.getpreferredencoding(False))))
    existing = {row[0].lstrip("\\").casefold() for row in rows if row}
    expected = {name: task_xml(name, root, PYTHON, sid, now) for name in TASKS}
    for name, xml in expected.items():
        if name.casefold() in existing:
            verify(parse_xml(native("/Query", "/TN", name, "/XML")), ET.fromstring(xml))
    created = []
    try:
        for name, xml in expected.items():
            if name.casefold() not in existing:
                path = folder / (name + ".xml")
                path.write_bytes(xml)
                native("/Create", "/TN", name, "/XML", str(path))
                created.append(name)
            verify(parse_xml(native("/Query", "/TN", name, "/XML")), ET.fromstring(xml))
    except Exception:
        for name in reversed(created):
            native("/Delete", "/TN", name, "/F")
        raise
    print("Verified tasks: " + ", ".join(TASKS))


if __name__ == "__main__":
    install()
