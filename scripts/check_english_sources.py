"""Check for Han characters and East Asian punctuation in project source."""

from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[1]
LOCALIZED_UI_RESOURCES = {
    "frontend/src/locales/zh-Hans.json",
    "frontend/src/locales/zh-Hant.json",
}
EAST_ASIAN_TEXT = re.compile(
    r"[\u2e80-\u2fdf\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff"
    r"\uf900-\ufaff\uff01-\uff60\U00020000-\U0002fa1f\U00030000-\U000323af]"
)


def main() -> int:
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT
    ).decode("utf-8").split("\0")
    failures = 0
    scanned = 0
    for name in sorted(set(paths) - {""}):
        if EAST_ASIAN_TEXT.search(name):
            print(f"Non-English filename: {ascii(name)}")
            failures += 1
        path = ROOT / name
        if not path.exists():
            # A tracked file being deleted has no working-tree content.
            continue
        if path.is_symlink() or not path.is_file():
            continue
        content = path.read_bytes()
        if b"\0" in content:
            continue
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            print(f"Invalid UTF-8 source: {ascii(name)}")
            failures += 1
            continue
        scanned += 1
        if name in LOCALIZED_UI_RESOURCES:
            continue
        for line_number, line in enumerate(text.splitlines(), 1):
            if match := EAST_ASIAN_TEXT.search(line):
                print(f"{ascii(name)}:{line_number}: U+{ord(match[0]):04X}")
                failures += 1
    if failures:
        return 1
    print(f"Checked {scanned} UTF-8 text files. English-only source rules passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
