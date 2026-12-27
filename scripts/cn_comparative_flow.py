"""Independently locate each statement heading and owner row from positioned glyphs and text runs."""
from __future__ import annotations

from collections import Counter
import gzip
import json
import re
import shutil

from deepstock.data.store import digest
from scripts.cn_comparative_scope import BOTH, NOT_INCOME, OWNER, PROFIT, READERS, SOLO, VERSIONS, pin, require
from scripts.cn_prior_scaled import axes, page_chars
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_interim_comparisons import SUBJECT


PREFIX = re.compile(r"^(?:[\d\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341.\u3001:()]+)?")
CLEAN = re.compile(r"[0-9,.%()+\-\u2014\uff0d]+")
MINUS = re.compile(r"\u5c11\u6570\u80a1\u4e1c\u635f\u76ca|\u7efc\u5408\u6536\u76ca|\u6263\u9664\u975e\u7ecf\u5e38\u6027|\u5f52\u5c5e\u4e8e\u5c11\u6570\u80a1\u4e1c|\u6bcf\u80a1\u6536\u76ca")
MONEY = re.compile(r"[0-9]+(?:,[0-9]{3})*\.[0-9]{2}")


def coordinate(file, source, page, root, *, refresh=False, legacy=False):
    """Keep private page coordinates on the collecting host."""
    require(re.fullmatch(r"[a-f0-9]{64}", source) and type(page) is int and page > 0, "Invalid page or source")
    folder = root / source if not legacy else root / "legacy" / source
    target = folder / (str(page) + ".json.gz")
    if not target.is_file() or refresh:
        device = next(p for p in (root, *root.parents) if p.exists())
        require(shutil.disk_usage(device).free > 12 * 2**30 + 32 * 2**20, "Insufficient page reserve")
        data = page_chars(file, page, legacy=legacy)
        packet = dict(source=source, page=page, readers=VERSIONS, points=data, proof=pin(data))
        if not target.exists():
            folder.mkdir(parents=True, exist_ok=True)
            raw = json.dumps(packet, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("ascii")
            tmp = target.with_suffix(".temp")
            with tmp.open("xb") as output:
                output.write(gzip.compress(raw, mtime=0))
            tmp.replace(target)
        require(pin(json.loads(gzip.decompress(target.read_bytes()))) == pin(packet), "Position data changed")
    packet = json.loads(gzip.decompress(target.read_bytes()))
    require(packet["source"] == source and packet["page"] == page and packet["readers"] == VERSIONS
            and set(packet["points"]) == set(READERS) and packet["proof"] == pin(packet["points"]),
            "Unverified geometry capture")
    return packet["points"]


def owner_rows(lines):
    """Match one printed owner label, including split labels, without borrowing another amount row."""
    found = []
    for i, line in enumerate(lines):
        if "\u5f52\u5c5e" not in line or MINUS.search(line):
            continue
        start = len(CLEAN.sub("", line))
        text = ""
        monetary = 0
        for j in range(i, min(i + 5, len(lines))):
            if MINUS.search(lines[j]):
                break
            monetary += bool(MONEY.search(lines[j]))
            if monetary > 1:
                break
            text += CLEAN.sub("", lines[j])
            if match := SUBJECT.search(text):
                if match.start() < start:
                    found.append([i, j])
                break
    return found


def heading(line):
    if NOT_INCOME.search(line):
        return "other"
    if PROFIT not in line:
        return None
    label = PREFIX.sub("", line)
    if SOLO.fullmatch(label):
        return "solo"
    if BOTH.fullmatch(label):
        return "consolidated"
    return "unknown"


def inspect(pages, current):
    """Use only physical line order. A caption below the row cannot establish its scope."""
    visible = owner_rows(pages[current])
    if len(visible) != 1:
        return dict(result="multiple_rows" if visible else "no_row", rows=visible)
    target, last = visible[0]
    after = [i for i, x in enumerate(pages[current]) if i > last and heading(x) == "solo"]
    for page in range(current, max(0, current - 3), -1):
        if page not in pages:
            return dict(result="earlier_page", rows=visible)
        lines = pages[page][:target] if page == current else pages[page]
        for i in range(len(lines) - 1, -1, -1):
            title = heading(lines[i])
            if title is not None:
                return dict(result=title, rows=visible, page=page, line=i, later_solo=after,
                            title=pin(lines[i]))
    return dict(result="no_heading", rows=visible)


def compare(first, other):
    result = first["result"]
    if result != other["result"]:
        return "disagree"
    if result in ("solo", "consolidated"):
        if first["page"] != other["page"] or first["title"] != other["title"]:
            return "different_title"
    return result


PLAIN = re.compile(r"(?:\u5e74\u521d(?:\u81f3|\u5230)\u62a5\u544a\u671f\u671f?\u672b|\u672c\u62a5\u544a\u671f)?\u5229\u6da6\u8868(?:\(\d{4}\u5e74\d+-\d+\u6708\))?")
LITERAL = re.compile(r"(-?)((?:[1-9]\d{0,2}(?:,\d{3})+|[1-9]\d*|0))\.(\d{2})")
MALFORMED = re.compile(r"[\d.,%\+\-~\u2013\u2014\u2212\uff0d(]$")
SALES = re.compile(r"\u8425\u4e1a\u603b\u6536\u5165|\u8425\u4e1a\u6536\u5165|\u5229\u606f\u6536\u5165")


def literals(rows):
    """Re-read consecutive signed cells. Never search for a supplied amount or bridge across a second row."""
    lines = [s for s in rows if re.search(r"\d\.\d", s)]
    if len(lines) != 1 or "%" in lines[0]:
        return []
    line, = lines
    found = list(LITERAL.finditer(line))
    if len(found) not in (2, 4) or found[-1].end() != len(line):
        return []
    if MALFORMED.search(line[:found[0].start()]) or any(a.end() != b.start() for a, b in zip(found, found[1:])):
        return []
    return [amount(int(x[1] + x[2].replace(",", "") + x[3])) for x in found]


def explicit(text, reader):
    """Only the run reader may collapse up to four whole copies of one caption at the same location."""
    name = PREFIX.sub("", text).removesuffix("\u5355\u4f4d:\u5143")
    if BOTH.fullmatch(name):
        return name
    if reader == "pypdf":
        for copies in (2, 3, 4):
            segment = name[:len(name) // copies]
            if segment * copies == name and BOTH.fullmatch(segment):
                return segment


QUARTER = "(7-9\u6708)"
YEAR = "(1-9\u6708)"
PAIRED = ("\u9879\u76ee", "\u672c\u671f\u91d1\u989d" + QUARTER, "\u4e0a\u671f\u91d1\u989d" + QUARTER,
          "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d" + YEAR, "\u4e0a\u5e74\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d" + YEAR)


def exact_columns(rows, expected):
    """A valid vertical cut must keep every run whole, preserve x order and reproduce each full caption."""
    words = sorted((x, i, index, s) for i, (_, row) in enumerate(rows)
                   for index, (x, s) in enumerate(row) if s)
    k = 0
    for name in expected:
        start, length = k, 0
        while k < len(words) and length < len(name):
            length += len(words[k][-1])
            k += 1
        if length != len(name) or (k < len(words) and words[k - 1][0] >= words[k][0]):
            return False
        column = sorted(words[start:k], key=lambda w: (w[1], w[0], w[2]))
        if "".join(v[-1] for v in column) != name:
            return False
    return k == len(words)


def four_column_header(lines, top):
    """Partition the complete heading above revenue without using any earnings position or amount."""
    parts = []
    for j in range(top + 1, min(top + 15, len(lines))):
        row = lines[j][1]
        text = "".join(v for _, v in row)
        if SALES.search(text):
            break
        parts.append((text, row))
    starts = [j for j, (s, _) in enumerate(parts)
              if any(w in s for w in ("\u5e74\u521d\u81f3\u62a5", "\u4e0a\u5e74\u5e74\u521d", "\u9879\u76ee", "\u672c\u671f\u91d1\u989d"))]
    return bool(starts) and exact_columns(parts[min(starts):], PAIRED)


def by_company(top, header, period):
    """One group, one company, both explicitly current then prior. Require all four date labels."""
    year = int(period[:4])
    month = int(period[4:6])
    label = PREFIX.sub("", top)
    if not label.startswith(("\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868(", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868(")) or month != 9:
        return
    period_end = f"({year}\u5e741-9\u6708)"
    duration = label.split("(", 1)[0]
    if label.replace("\u2014", "-") not in (duration + period_end, duration + period_end.replace("-", "")):
        return
    dates = f"{year}\u5e741-9\u6708{year - 1}\u5e741-9\u6708"
    if header.count("\u5408\u5e76\u6bcd\u516c\u53f8\u9879\u76ee" + dates + dates) == 1:
        return duration


def scope_check(pages, reader, current, decision, grids, period):
    """Qualify titles independently from amount extraction. Require physical consolidated labels in a mixed table."""
    if decision["result"] not in ("consolidated", "unknown"):
        return None
    first, line = decision["page"], decision["line"]
    top = pages[first][line]
    if reader == "pypdf" and top.count(PROFIT) > 1 and not explicit(top, reader):
        return None
    start, stop = decision["rows"][0]
    context = [s for n in range(first, current + 1)
               for s in pages[n][line if n == first else 0:start if n == current else None]]
    section = "".join(context)
    income = SALES.search(section)
    header = section[:income.start()] if income else section[:250]
    if owner_rows(context[1:]):
        return None
    if top.count(PROFIT) > 1 and sum(PROFIT in t for _, t in grids[first][line][1]) != 1:
        return None
    if group := explicit(top, reader):
        title, kind = group, "group"
    elif PLAIN.fullmatch(PREFIX.sub("", top)) and len(OWNER.findall(header)) == 1:
        title, kind = PREFIX.sub("", top), "mixed"
    elif dated := by_company(top, header, period):
        title, kind = dated, "by_company"
    else:
        return None
    raw = literals(pages[current][start:stop + 1])
    indices = roles(header, kind, len(raw))
    if len(raw) == 4 and kind == "group" and period.endswith("0930") and not indices:
        if four_column_header(grids[first], line):
            indices = [2, 3]
        elif (first < current and not SALES.search("".join(pages[first][line:]))
              and four_column_header(grids[first + 1], -1)):
            indices = [2, 3]
    return dict(kind=kind, title=pin(title), page=first, header=pin(header), values=raw,
                repeated=top.count(PROFIT) > 1, roles=indices)


def roles(header, kind, count):
    """Only assign a role to a four-column row using printed subheadings."""
    if kind == "by_company":
        return [0, 1] if count == 4 else []
    if kind == "mixed":
        return [0, 2] if count == 4 and OWNER.search(header) else []
    if count == 2 and "\u6bcd\u516c\u53f8" not in header:
        return [0, 1]
    if count != 4 or "\u6bcd\u516c\u53f8" in header:
        return []
    text = header.replace("\u2014", "-").replace("\u81f3", "-")
    if "\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d\u672c\u671f7-9\u6708\u4e0a\u671f7-9\u6708" in text:
        return [0, 1]
    if "".join(PAIRED) in header:
        return [2, 3]
    return []


def qualify(readings, claims, period):
    """Preserve unresolved positions even if another page also has a clean reading."""
    shared = [r for r in claims if r["shared"]]
    checks = dict(shared=bool(shared), caution=any(r["caution"] for r in claims), certified=None,
                  repeated=False, amounts="unverified")
    if not all(readings):
        return checks
    left, right = readings
    if any(left[k] != right[k] for k in ("title", "page", "kind")):
        return checks
    checks.update(certified=left["kind"], repeated=right["repeated"])
    if not shared:
        checks["amounts"] = "unshared"
        return checks
    if not left["roles"] or not right["roles"]:
        checks["amounts"] = "unclear"
        return checks
    if left["roles"] != right["roles"] or left["values"] != right["values"]:
        checks["amounts"] = "disagree"
        return checks
    a, b = [left["values"][j] for j in left["roles"]]
    if period.endswith("1231"):
        match = all(r["values"][0] == a and (len(r["values"]) == 1 or r["values"][1] in (None, b))
                    for r in shared)
    else:
        match = all(r["values"][:2] == [a, b] for r in shared)
    checks["amounts"] = "same" if match else "mismatch"
    return checks


def positions(file, source, pages, folder, entry, *, refresh=False, legacy=False):
    points = {}
    plain = {k: {} for k in READERS}
    grids = {k: {} for k in READERS}
    results = []
    for n in pages:
        for j in range(n, max(0, n - 3), -1):
            if j not in points:
                raw = coordinate(file, source, j, folder, refresh=refresh, legacy=legacy)
                points[j] = pin(raw)
                for name in READERS:
                    grids[name][j] = axes(raw[name])
                    plain[name][j] = ["".join(s for _, s in line) for _, line in grids[name][j]]
            checks = [inspect(plain[name], n) for name in READERS]
            if not any(r["result"] == "earlier_page" for r in checks):
                break
        require(all(v["result"] != "earlier_page" for v in checks), "Unfinished position search")
        scopes = [scope_check(plain[name], name, n, check, grids[name], entry["period"])
                  for name, check in zip(READERS, checks, strict=True)]
        claims = [r for r in entry["statements"] if r["page"] == n]
        results.append(dict(page=n, decisions=checks, state=compare(*checks), scopes=scopes,
                            **qualify(scopes, claims, entry["period"])))
    require(digest(file) == source, "Changed PDF during analysis")
    return dict(source=source, pages=results, positions=pin(points), inspected=len(points))


def audit(files, stores, folder, *, refresh=False, progress=False):
    import pypdf
    import pypdfium2

    require([str(pypdfium2.PYPDFIUM_INFO), pypdf.__version__] == VERSIONS, "Different reading libraries")
    out = {}
    for path, entry in sorted(files.items()):
        affected = sorted({r["page"] for r in entry["statements"]})
        if not affected:
            continue
        held = resolve(path, stores)
        require(held and held[1] == entry["source"], "Cross-page source differs")
        file, source = held
        result = positions(file, source, affected, folder, entry, refresh=refresh, legacy=entry["legacy"])
        out[path] = dict(result, record=pin(entry))
        if progress and len(out) % 50 == 0:
            print(json.dumps(dict(located=len(out))), flush=True)
    return out


def summary(entries):
    checked = [p for row in entries.values() for p in row["pages"]]
    shared = [p for p in checked if p["shared"]]
    return dict(candidates=len(checked), shared=len(shared),
                caution=sum(t["caution"] for t in checked), confirmed=Counter(t["certified"] or "unconfirmed" for t in checked),
                certified=sum(bool(t["certified"]) for t in shared), repeated=sum(t["repeated"] for t in shared),
                signed=Counter(t["amounts"] for t in shared), documents=len(entries), pages=sum(v["inspected"] for v in entries.values()),
                decisions=Counter(t["state"] for v in entries.values() for t in v["pages"]),
                clear=sum(all(t["state"] == "consolidated" for t in v["pages"]) for v in entries.values()))
