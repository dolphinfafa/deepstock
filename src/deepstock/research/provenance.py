"""Locale- and line-ending-independent Git access and file hashes for research provenance.

Windows nodes default to a non-UTF-8 locale (for example GBK) and to
``core.autocrlf=true``. Provenance checks must give the same answer there as on
the server, so:

- Git output is read as bytes and decoded as strict UTF-8, never with the
  locale's default encoding.
- Committed files are read from the Git blob (``git cat-file blob``), which no
  checkout setting rewrites.
- Hashes of tracked text files are taken over LF-normalised bytes, which equal
  the committed blob bytes whatever the working tree's line endings are.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import subprocess

# Fixed output settings, so user or system Git config cannot change what is parsed.
GIT_OPTIONS = ("-c", "core.quotepath=off", "-c", "i18n.logOutputEncoding=UTF-8")


class GitOutputError(ValueError):
    """Git printed bytes that are not valid UTF-8."""


@dataclass(frozen=True)
class GitResult:
    returncode: int
    stdout: str
    stderr: str


def git_bytes(root: Path, *args: str) -> subprocess.CompletedProcess:
    """Run git and return raw bytes; no text decoding happens here."""
    return subprocess.run(["git", *GIT_OPTIONS, *args], cwd=root, capture_output=True, check=False)


def git(root: Path, *args: str, check: bool = False) -> GitResult:
    """Run git; stdout is decoded as strict UTF-8, stderr (diagnostics only) with replacement."""
    raw = git_bytes(root, *args)
    if check and raw.returncode != 0:
        raise subprocess.CalledProcessError(raw.returncode, raw.args, raw.stdout, raw.stderr)
    try:
        stdout = raw.stdout.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        raise GitOutputError(f"git {' '.join(args[:2])} printed non-UTF-8 output") from error
    return GitResult(raw.returncode, stdout, raw.stderr.decode("utf-8", errors="replace"))


def committed_blob(root: Path, rev: str, path: str) -> bytes | None:
    """Exact committed bytes of ``path`` at ``rev``, or None if it is not there."""
    raw = git_bytes(root, "cat-file", "blob", f"{rev}:{path}")
    return raw.stdout if raw.returncode == 0 else None


def lf_bytes(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def text_sha256(path: Path) -> str:
    """SHA-256 of a tracked text file with CRLF normalised to LF (equals the committed blob's hash)."""
    return hashlib.sha256(lf_bytes(Path(path).read_bytes())).hexdigest()


def text_sha256_forms(path: Path) -> tuple[str, str]:
    """(LF hash, CRLF hash) of the same text; the CRLF form only identifies legacy Windows records."""
    data = lf_bytes(Path(path).read_bytes())
    return hashlib.sha256(data).hexdigest(), hashlib.sha256(data.replace(b"\n", b"\r\n")).hexdigest()
