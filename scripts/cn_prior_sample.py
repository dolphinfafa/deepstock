"""Fixed development diagnostics, without investment decisions, imputation or sealed data."""
from __future__ import annotations

from collections import Counter, defaultdict
import gzip
import json

from scripts.capture_cn_statement_versions import EXTRA
from scripts.cn_prior_directory import ALERTS, QUEUE
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_statement_evidence import require

PRIOR = "0f0cb82b80ce796f402924aae3ad24c8b2798af8b091a53c8be941957327692a"


def open_register(folder, key):
    packet = json.loads(gzip.decompress((folder / (key + ".json.gz")).read_bytes()))
    require(pin(packet) == key and packet["strategy_input_approved"] is False
            and packet["returns_examined"] is False and packet["holdout_locked"] is True, "Changed evidence")
    return packet


def sample(base):
    packet = open_register(base / EXTRA.name / "review", PRIOR)
    require(packet["original"] == ALERTS and packet["queue_sha256"] == QUEUE, "Outside registered alerts")
    rows = [r for r in packet["records"] if r["attributes"]["state"] != "different"]
    keys = [r["item"] for r in rows]
    require(pin(keys) == QUEUE and len(rows) == 1636 and len({k[0] for k in keys}) == 225
            and len({tuple(k[:6]) for k in keys}) == 450 and len({(k[0], k[6]) for k in keys}) == len(keys),
            "Changed earlier period sample")
    return rows


def category(value):
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def results(group, fields):
    """Count original supplier pairs once. If a date or status changes among uses, preserve that change."""
    pairs = defaultdict(list)
    for r in group:
        pairs[tuple(r["item"][:6])].append(r)
    out = {}
    for field in fields:
        values = []
        for rows in pairs.values():
            found = {category(r[field]) for r in rows}
            values.append(next(iter(found)) if len(found) == 1 else "varies")
        out[field] = dict(pairs=Counter(values), months=Counter(category(r[field]) for r in group))
    return dict(count=len(pairs), uses=len(group), codes=len({r["item"][0] for r in group}), fields=out)


def groups(records, fields):
    return {group: results([r for r in records if group == "all" or group == r["group"]], fields)
            for group in ("all", "opposite", "ambiguous")}


def days(items, own, cutoff):
    """Retain every visible record, even if its title was subsequently marked cancelled."""
    require(own < cutoff <= "20201231", "Unusable release or cutoff")
    visible = {d: sorted(paths) for d, paths in sorted(items.items()) if d < cutoff and paths}
    first, last = min(visible, default=None), max(visible, default=None)
    return dict(own=visible.get(own, []), first=visible.get(first, []), latest=visible.get(last, []),
                dates=sorted(visible), revisions=[p for d, paths in visible.items() if d > own for p in paths])
