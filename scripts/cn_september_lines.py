"""Read ruled cells and original runs on the same physical page. Never preserve a collapsed sign."""
from __future__ import annotations

from collections import defaultdict
import gzip
import json
import math
import re
import shutil
import unicodedata

from scripts.cn_comparative_flow import coordinate
from scripts.cn_comparative_scope import READERS, VERSIONS, pin, require
from scripts.cn_prior_scaled import axes
from scripts.report_cn_interim_comparisons import norm


def ruled(file, page_number):
    """Use only axis-aligned, thin vertical rule rectangles. Keep spaces in unmodified reader runs."""
    import pypdf
    runs, bars = [], []

    def shape(symbol, operands, cm, tm):
        if symbol != b"re" or cm[1] or cm[2]:
            return
        x, y, w, h = map(float, operands)
        if not (0 < abs(w * cm[0]) < 2 and abs(h * cm[3]) > 3):
            return
        left, base = x * cm[0] + cm[4], y * cm[3] + cm[5]
        top = base + h * cm[3]
        bars.append([round(v, 2) for v in (left, min(base, top), max(base, top))])

    def collect(text, cm, tm, font, size):
        if not text.strip():
            return
        x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
        y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
        runs.append([round(x, 2), round(y, 2), text])

    with pypdf.PdfReader(str(file), strict=False) as source:
        page = source.pages[page_number - 1]
        turn = int(page.rotation)
        page.extract_text(visitor_operand_before=shape, visitor_text=collect)
    return dict(bars=bars, runs=runs, rotation=turn)


def material(file, source, page, root, *, refresh=False):
    """Keep both native views, coordinates and ruled rectangles local. Refuse to replace prior bytes."""
    both = coordinate(file, source, page, root / "scope-pages", refresh=refresh)
    folder = root / "september-lines" / source
    dest = folder / (str(page) + ".json.gz")
    if not dest.exists() or refresh:
        require(shutil.disk_usage(root).free > 12 * 2**30 + 32 * 2**20, "Insufficient reserve for September")
        data = ruled(file, page)
        record = dict(source=source, versions=VERSIONS, page=page, data=data, proof=pin(data))
        if not dest.exists():
            folder.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_suffix(".part")
            raw = json.dumps(record, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")
            with tmp.open("xb") as output:
                output.write(gzip.compress(raw, mtime=0))
            tmp.replace(dest)
        require(pin(json.loads(gzip.decompress(dest.read_bytes()))) == pin(record), "September page changed")
    packet = json.loads(gzip.decompress(dest.read_bytes()))
    data = packet["data"]
    require(packet["source"] == source and packet["versions"] == VERSIONS and packet["page"] == page
            and packet["proof"] == pin(data) and both["pypdf"] == [[x, y, norm(s)] for x, y, s in data["runs"]]
            and set(both) == set(READERS), "Different original page or unverified runs")
    return dict(**data, glyphs=both["pdfium"])


def visible(text):
    return norm(text).replace("\u2014", "-").replace("\u2212", "-")


HEADER = ("\u9879\u76ee", "\u672c\u671f\u91d1\u989d(7-9\u6708)", "\u4e0a\u671f\u91d1\u989d(7-9\u6708)", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)", "\u4e0a\u5e74\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)")
DIGITS = re.compile(r"-?(?:0|[1-9][0-9]*|[1-9][0-9]{0,2}(?:,[0-9]{3})+)(?:\.[0-9]{1,2})?")
NET = re.compile(r"\u4e94\u3001\u51c0\u5229\u6da6(?:\(\u51c0\u4e8f\u635f\u4ee5[\u201c\"]?-[\u201d\"]?\u53f7\u586b\u5217\))?")
OWNER = re.compile(r"\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8(?:\u6240\u6709\u8005|\u80a1\u4e1c)\u7684\u51c0\u5229\u6da6")
MINORITY = re.compile("\u5c11\u6570\u80a1\u4e1c\u635f\u76ca")
END = re.compile(r"\u516d\u3001(?:\u6bcf\u80a1\u6536\u76ca:?|\u5176\u4ed6\u7efc\u5408\u6536\u76ca\u7684\u7a0e\u540e\u51c0\u989d)")
RULES = (NET, OWNER, MINORITY, END)


def boundaries(data):
    """Six identical extents for five compartments. Skip skewed, rotated and merged layouts."""
    if data["rotation"]:
        return []
    groups = defaultdict(list)
    for x, bottom, top in data["bars"]:
        if all(math.isfinite(v) for v in (x, bottom, top)) and 7 < top - bottom < 110:
            groups[bottom, top].append(x)
    ranges = []
    for (bottom, top), bars in groups.items():
        cuts = sorted(bars)
        if len(cuts) == 6 and min(b - a for a, b in zip(cuts, cuts[1:])) > 44:
            ranges.append((bottom, top, cuts))
    return sorted(ranges, reverse=True)


def parts(data, bounds):
    """Collect native labels and values separately. Do not place a missing value in an adjacent cell."""
    bottom, top, cuts = bounds
    inside = [(x, y, w) for x, y, w in data["glyphs"] if bottom <= y <= top]
    runs = [s for _, y, s in data["runs"] if bottom <= y <= top]
    glyphs = [""] * 5
    levels = [set() for _ in range(5)]
    detached = False
    for y, row in axes(inside):
        last, previous = None, ""
        for x, s in row:
            pos = sum(x >= v for v in cuts) - 1
            if not 0 <= pos < 5:
                return None
            if pos and previous and visible(previous) == "-" and x - last > 9 and s.isdecimal():
                detached = True
            levels[pos].add(y)
            glyphs[pos] += s
            previous, last = s, x
    words = unicodedata.normalize("NFKC", " ".join(runs)).replace("\u2212", "-").split()
    name = "".join(w for w in words if not DIGITS.fullmatch(w))
    tokens = [w for w in words if DIGITS.fullmatch(w)]
    broken = any(w == "-" and i + 1 < len(words) and DIGITS.fullmatch(words[i + 1]) for i, w in enumerate(words))
    return dict(native=[visible(name), tokens], physical=[visible(w) for w in glyphs],
                split=bool(broken or detached or any(len(s) > 1 for s in levels[1:])),
                title=visible("".join(runs)), ranges=[bottom, top], cuts=cuts)


def rows(data, number):
    result = []
    for i, bounds in enumerate(boundaries(data)):
        fields = parts(data, bounds)
        if fields:
            result.append(dict(**fields, page=number, ordinal=i))
    return result


def begins(data):
    return [j for j, row in enumerate(data)
            if row["title"] == "".join(HEADER) and tuple(row["physical"]) == HEADER]


def values(row):
    """Demand four printed positions on a single line and the identical four original tokens."""
    label, *sequence = row["physical"]
    raw_label, raw = row["native"]
    if row["split"]:
        return "split", None
    if label != raw_label:
        return "label", None
    if not all(DIGITS.fullmatch(w) for w in sequence):
        return "blank" if "" in sequence else "format", None
    if raw != sequence:
        return "runs", None
    return "matched", sequence


def aligned(first, second):
    return all(abs(a - b) < 1 for a, b in zip(first["cuts"], second["cuts"], strict=True))


def contiguous(first, second):
    if not aligned(first, second):
        return False
    if first["page"] == second["page"]:
        return second["ordinal"] == first["ordinal"] + 1 and -0.2 <= first["ranges"][0] - second["ranges"][1] < 2
    return (second["page"] == first["page"] + 1 and second["ordinal"] == 0
            and first["ranges"][0] < 135 and second["ranges"][1] > 670)


def blank(row):
    return not row["native"][1] and not any(row["physical"][1:]) and not row["split"]


def joint(first, second):
    if first["page"] == second["page"] or not contiguous(first, second):
        return
    if not (blank(first) or blank(second)):
        return
    donor = second if blank(first) else first
    raw = first["native"][0] + second["native"][0]
    name = first["physical"][0] + second["physical"][0]
    return dict(**{k: donor[k] for k in ("split", "cuts", "page", "ordinal", "ranges")},
                native=[raw, donor["native"][1]], physical=[name] + donor["physical"][1:])


def address(row):
    return [row["page"], row["ordinal"] + 1, *row["ranges"]]


def read_part(table, k, rule):
    origin = table[k]
    row = origin
    at = [address(origin)]
    if not rule.fullmatch(origin["physical"][0]):
        if k == len(table) - 1:
            return "short", None
        row = joint(origin, table[k + 1])
        if not row or not rule.fullmatch(row["physical"][0]):
            return "label", None
        at.append(address(table[k + 1]))
    why, fields = values(row)
    if rule == END:
        physical, raw = row["physical"][0], row["native"][0]
        if "\u5176\u4ed6\u7efc\u5408\u6536\u76ca" in physical and re.fullmatch(r"[-0-9,.()]*", raw.removeprefix(physical)):
            raw = physical
        if raw != physical or ("\u6bcf\u80a1\u6536\u76ca" in physical and not blank(row)):
            return "end", None
        why, fields = "matched", []
    place = dict(label=at, location=address(row), source=pin(row), name=pin(row["physical"][0]))
    return why, (place, fields)


def extract(first, following):
    """Keep only one uninterrupted grid, with a required section delimiter after minority interests."""
    table = first + following
    starts = begins(table)
    if not first or not starts or starts[0] != 0:
        return "header", {}
    if len(starts) > 1:
        table = table[:starts[1]]
    header = table[0]
    trace = dict(title=address(header), columns=header["cuts"])
    if len(table) < 2 or not all(s.startswith(("\u4e00\u3001\u8425\u4e1a\u603b\u6536\u5165", "\u4e00\u3001\u8425\u4e1a\u6536\u5165")) for s in (
            table[1]["physical"][0], table[1]["title"])):
        return "revenue", trace
    leads = [i for i, row in enumerate(table) if aligned(header, row)
             and row["physical"][0].startswith("\u4e94\u3001\u51c0")]
    if len(leads) != 1:
        return "net_count", trace
    k, positions, fields = leads[0], [], []
    errors = []
    for rule in RULES:
        if k >= len(table):
            return "short", trace
        reason, item = read_part(table, k, rule)
        if not item:
            return reason, trace
        place, amounts = item
        k += len(place["label"])
        positions.append(place)
        if reason != "matched":
            errors.append(reason)
        fields.append(amounts)
    trace["positions"] = positions
    if not all(contiguous(a, b) for a, b in zip(table[:k-1], table[1:k])):
        return "disjoint", trace
    if errors:
        trace["issues"] = errors
        return "split" if "split" in errors else errors[0], trace
    trace["tokens"] = fields[:3]
    return "matched", trace
