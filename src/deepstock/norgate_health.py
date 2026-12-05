"""Bounded aggregate Norgate health checks from the server digest bridge."""
from __future__ import annotations

from datetime import date, datetime, timezone
import os
from pathlib import Path
import shlex
import subprocess
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, model_validator

MARKER = "DEEPSTOCK_NORGATE_HEALTH_V1 "
REMOTE_COMMAND = (
    r"cd /d D:\workspace\deepstock && "
    r"D:\workspace\conda-envs\deepstock\python.exe -u -m scripts.probe_norgate_connection"
)
SSH_OPTIONS = [
    "-o", "BatchMode=yes", "-o", "ConnectTimeout=6", "-o", "IdentitiesOnly=yes",
    "-o", "StrictHostKeyChecking=yes", "-o", "ServerAliveInterval=5",
    "-o", "ServerAliveCountMax=2",
]


class ProviderResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["connected", "stale", "no_quotes", "sdk_exit", "sdk_error", "sdk_timeout"]
    expected_date: date | None = None
    latest_date: date | None = None

    @model_validator(mode="after")
    def valid_dates(self):
        if self.status in ("connected", "stale"):
            if self.expected_date is None or self.latest_date is None:
                raise ValueError("A successful query requires both dates")
            if self.status == "connected" and self.latest_date != self.expected_date:
                raise ValueError("Connected status requires current coverage")
            if self.status == "stale" and self.latest_date >= self.expected_date:
                raise ValueError("Stale status requires an older data date")
        return self


def read_provider_result(stdout: str) -> ProviderResult:
    lines = [line.removeprefix(MARKER) for line in stdout.splitlines() if line.startswith(MARKER)]
    if len(lines) != 1 or len(lines[0]) > 1024:
        raise ValueError("One bounded provider result required")
    return ProviderResult.model_validate_json(lines[0])


def ssh_command(identity: Path) -> list[str]:
    jump = shlex.join(["ssh", *SSH_OPTIONS, "-i", str(identity), "-W", "%h:%p", "root@frps.yios.cn"])
    return [
        "ssh", *SSH_OPTIONS, "-o", f"ProxyCommand={jump}", "-p", "20008",
        "-i", str(identity), "admin@127.0.0.1", REMOTE_COMMAND,
    ]


def _stamp() -> str:
    return datetime.now(timezone.utc).astimezone(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M:%S")


def check_norgate() -> str:
    """Return safe email text; never include SSH or SDK diagnostic output."""
    key = os.getenv("DEEPSTOCK_NORGATE_PROBE_SSH_IDENTITY", "").strip()
    if not key or not Path(key).is_file():
        return f"Norgate connectivity ({_stamp()} Beijing time): Not verified — probe identity unavailable."
    try:
        run = subprocess.run(ssh_command(Path(key)), capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=50, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        message = "Not verified — quantitative computer connection or remote probe timed out."
    except OSError:
        message = "Not verified — SSH could not be started."
    else:
        if run.returncode:
            message = "Not verified — SSH or remote command failed."
        else:
            try:
                result = read_provider_result(run.stdout)
            except ValueError:
                message = "Not verified — remote probe returned no valid result."
            else:
                message = format_provider_result(result)
    return f"Norgate connectivity ({_stamp()} Beijing time): {message}"


def format_provider_result(result: ProviderResult) -> str:
    if result.status == "connected":
        return f"Connected. Latest SPY daily bar: {result.latest_date}; expected: {result.expected_date}."
    if result.status == "stale":
        return f"Connected, but data are stale. Latest SPY daily bar: {result.latest_date}; expected: {result.expected_date}."
    messages = {
        "no_quotes": "Unavailable — SDK returned no recent SPY daily bars.",
        "sdk_exit": "Unavailable — SDK exited without completing the quote query.",
        "sdk_error": "Unavailable — SDK or quote query failed.",
        "sdk_timeout": "Unavailable — SDK or quote query timed out.",
    }
    return messages[result.status]
