"""Kenneth French data library daily factors (owner-approved free academic source, 2026-12-08).

The library revises history when it is rebuilt, so the files are pinned by
SHA-256 in each study. Factors are risk controls for alpha measurement and
are never trading signals, so revisions cannot leak future information into
an event decision.
"""
from __future__ import annotations

import io
import zipfile

import pandas as pd

FIVE_FACTOR_DAILY = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_5_Factors_2x3_daily_CSV.zip"
MOMENTUM_DAILY = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Momentum_Factor_daily_CSV.zip"


def read_zip_csv(payload: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        names = [n for n in archive.namelist() if n.lower().endswith(".csv")]
        if len(names) != 1:
            raise ValueError(f"Expected one CSV in the factor archive, found {names}")
        return archive.read(names[0]).decode("latin-1")


def parse_french_daily(text: str) -> pd.DataFrame:
    """Parse the first daily table of a French CSV; values become decimals (not percent)."""
    lines = text.splitlines()
    header_at = next((i for i, line in enumerate(lines)
                      if line.startswith(",") and any(c.isalpha() for c in line)), None)
    if header_at is None:
        raise ValueError("Factor header row not found")
    columns = [c.strip() for c in lines[header_at].split(",")[1:]]
    rows = []
    for line in lines[header_at + 1:]:
        parts = [p.strip() for p in line.split(",")]
        if not parts or not parts[0].isdigit() or len(parts[0]) != 8:
            break
        rows.append([parts[0], *[float(v) / 100.0 for v in parts[1:len(columns) + 1]]])
    if not rows:
        raise ValueError("No daily factor rows")
    frame = pd.DataFrame(rows, columns=["date", *columns])
    frame["date"] = pd.to_datetime(frame["date"], format="%Y%m%d")
    frame = frame.set_index("date")
    if frame.index.has_duplicates or not frame.index.is_monotonic_increasing:
        raise ValueError("Factor dates must be unique and ordered")
    return frame


def combine(five: pd.DataFrame, momentum: pd.DataFrame) -> pd.DataFrame:
    mom = momentum.rename(columns={momentum.columns[0]: "MOM"})[["MOM"]]
    return five.join(mom, how="inner")
