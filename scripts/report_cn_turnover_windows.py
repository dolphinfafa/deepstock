"""Audit C1 source availability across complete historical windows without constructing a factor."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from deepstock.data.cn_panel import DAILY
from deepstock.research.portfolio.adapters.cn import CODE_CHANGES, normalize_session
from deepstock.research.provenance import text_sha256
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_status_history import HOME, manifest, population
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_listing_gaps import SESSION_SHA, disclosures, merge, pinned_sessions, supplement
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_panel_admission import POLICY, POLICY_SHA, listing_bounds
from scripts.report_cn_share_exercise import CODE, LISTING, REFRESH
from scripts.report_cn_statement_evidence import require
from scripts.report_cn_status_crosscheck import CAPTURES, PINS, secondary

AREA = "cn-turnover-evidence-20261227"
DAILY_PIN = "5d7b5010e7fc040afdbe54db4e4dc42405ea87d0d87fd2c61c358783867d7a44"
REGISTER = "2dc724cf9737d48ebff1634642e7105fae953e0159c879f76dae0d64af133d9b"
LABELS = ("outside", "quoted_positive", "quoted_zero", "confirmed_zero", "listing_gap", "invalid_basic",
          "unsupported_halt", "disputed_quote")
OFF, POSITIVE, ZERO, HALT, ABSENT, BASIC, HALT_CONFLICT, QUOTE_CONFLICT = range(8)
WITHHELD, RATE, FLOAT, TOTAL, TIE_RATE, TIE_FLOAT, TIE_TOTAL, UNKNOWN = (1, 2, 4, 8, 16, 32, 64, 128)
BAR_KEY, BASIC_KEY = 256, 512
FLAGS = {"bar_under_master": BAR_KEY, "basic_under_master": BASIC_KEY, "withheld": WITHHELD, "rate": RATE, "float": FLOAT, "total": TOTAL, "tie_rate": TIE_RATE,
         "tie_float": TIE_FLOAT, "tie_total": TIE_TOTAL, "unmeasured": UNKNOWN}


def units(value, scale):
    if value is None:
        return None
    exact = Decimal(str(value)) * scale
    if not exact.is_finite() or exact != int(exact):
        return None
    return int(exact)


def compare(bar, basic):
    """Check integer rounding intervals. Do not estimate a replacement field."""
    qty, price = units(bar["vol"], 100), units(bar["close"], 100)
    shares, total, rate, cap, full = (units(basic[k], 10000) for k in
                                      ("float_share", "total_share", "turnover_rate", "circ_mv", "total_mv"))
    if None in (qty, price, shares, total, rate, cap, full) or min(qty, price, shares, total, cap, full) <= 0 or rate < 0:
        return UNKNOWN
    flags = 0
    for delta, step, wrong, tie in [(qty * 1000000 - rate * shares, shares, RATE, TIE_RATE),
                                    (price * shares - cap * 100, 100, FLOAT, TIE_FLOAT),
                                    (price * total - full * 100, 100, TOTAL, TIE_TOTAL)]:
        flags |= wrong if abs(delta) * 2 > step else tie if abs(delta) * 2 == step else 0
    return flags


def classify(quoted, finite, zero, halted, trade, live):
    require(quoted.shape == finite.shape == zero.shape == halted.shape == trade.shape == live.shape
            and not np.any((quoted & halted) | (halted & ~zero) | (finite & ~quoted & ~halted) | (zero & ~finite))
            and np.all((trade[live] == 2) | (trade[live] == 3)) and not np.any((quoted | halted) & ~live),
            "Invalid activity evidence")
    states = np.zeros(live.shape, dtype=np.uint8)
    states[quoted & finite & ~zero] = POSITIVE
    states[quoted & zero] = ZERO
    states[halted] = HALT
    states[quoted & ~finite] = BASIC
    states[live & ~quoted & ~halted] = ABSENT
    states[halted & (trade == 3)] = HALT_CONFLICT
    states[quoted & (trade == 2)] = QUOTE_CONFLICT
    require(np.array_equal(states > OFF, live) and not np.any((states == ABSENT) & (trade != 2))
            and not np.any((states == QUOTE_CONFLICT) & ~finite), "Unverified source state")
    return states


def verify_quotes(data, normalized, codes, day, mask):
    """Resolve the raw exchange code separately. Require each normalized rate to retain its original value."""
    bars, basics = ({r["ts_code"]: r for r in data[k]} for k in ("daily", "daily_basic"))
    flags = np.zeros(mask.shape, dtype=np.uint16)
    reverse = {current: old for old, (current, change) in CODE_CHANGES.items() if day < change}
    raw = np.full(mask.shape, np.nan)
    for j in np.flatnonzero(mask):
        code = codes[j]
        symbol = reverse.get(code, code)
        # Two verified continuous renumberings only. Preserve any absence under the dated exchange symbol.
        if symbol not in bars or symbol not in basics:
            require(code in reverse, "Undocumented identifier change")
            flags[j] = (BAR_KEY if symbol not in bars else 0) | (BASIC_KEY if symbol not in basics else 0)
        bar = bars[symbol] if symbol in bars else bars[code]
        basic = basics[symbol] if symbol in basics else basics[code]
        require(bar["trade_date"] == basic["trade_date"] == day and basic["turnover_rate"] is not None
                and basic["turnover_rate"] >= 0, "Wrong daily rate source")
        if basic["total_mv"] >= basic["circ_mv"]:
            raw[j] = basic["turnover_rate"] / 100
        else:
            require(code == CODE and LISTING <= day < REFRESH, "Unexpected invalid basic")
        flags[j] |= compare(bar, basic)
    require(np.array_equal(raw[mask], normalized["turnover"][mask], equal_nan=True), "Daily rates differ")
    flags[mask & ~np.isfinite(normalized["open"])] |= WITHHELD
    return flags


def scan(base, progress=False):
    source, control = base / DEFAULT.name, base / HOME.name
    require(text_sha256(POLICY) == POLICY_SHA, "Changed C1 registration")
    _, days, names, read = pinned_sessions(source)
    codes, _ = population(source)
    saved = manifest(control, codes, "development")
    require(saved["sha256"] == PINS["development"] and saved["commit"] == CAPTURES["development"],
            "Changed secondary history")
    symbols = [n["ts_code"] for n in names]
    starts, stops = listing_bounds(names, days)
    _, trade, _ = secondary(control, days, names, starts, stops, saved)
    listings = merge(disclosures(), supplement())
    states = np.zeros(trade.shape, dtype=np.uint8)
    flags = np.zeros_like(states, dtype=np.uint16)
    for i, day in enumerate(days):
        live = (starts <= i) & (i < stops)
        data = {k: read(day, k) for k in DAILY}
        fields, stats = normalize_session(day, symbols, live, data)
        require(not any(stats[k] for k in ("obsolete_code", "invalid_bar", "outside_lifetime")), "Changed daily audit")
        rate = fields["turnover"]
        quoted = np.isfinite(fields["close"])
        states[i] = classify(quoted, np.isfinite(rate), rate == 0, fields["suspended"], trade[i], live)
        gaps = {r["symbol"] for r in listings if r["suspended_from"] <= day < r["stop_exclusive"]}
        require({symbols[j] for j in np.flatnonzero(states[i] == ABSENT)} == gaps, "Wrong suspension-of-listing coverage")
        flags[i] = verify_quotes(data, fields, symbols, day, quoted)
        if progress and (i == 0 or (i + 1) % 500 == 0):
            print(json.dumps(dict(processed=i + 1)), flush=True)
    axis = [[r["ts_code"], r["list_date"], r["delist_date"]] for r in names]
    return days, axis, states, flags


def control_summary(days, axis, states, flags):
    counts = {k: int((states == i).sum()) for i, k in enumerate(LABELS)}
    checks = {k: int(((flags & v) != 0).sum()) for k, v in FLAGS.items()}
    return dict(session_dates=pin(days), listings=pin(axis), states=sha256(states.tobytes()).hexdigest(),
                controls=sha256(flags.astype("<u2").tobytes()).hexdigest(), counts=counts, checks=checks, sessions=SESSION_SHA,
                secondary=PINS["development"], policy=POLICY_SHA)


def counted(mask, cuts, width):
    """Cross-check prefix differences against explicit trailing slices, both inclusive of the cutoff."""
    require(mask.dtype == np.bool_ and mask.ndim == 2 and 0 < width <= len(mask) < 32767
            and cuts.ndim == 1 and len(cuts) and np.issubdtype(cuts.dtype, np.integer)
            and cuts[0] + 1 >= width and cuts[-1] < len(mask) and np.all(np.diff(cuts) > 0),
            "Wrong history window")
    running = np.zeros((len(mask) + 1, mask.shape[1]), dtype=np.int16)
    np.cumsum(mask, axis=0, dtype=np.int16, out=running[1:])
    out = running[cuts + 1] - running[cuts + 1 - width]
    direct = np.stack([np.count_nonzero(mask[t + 1 - width:t + 1], axis=0) for t in cuts])
    require(np.array_equal(out, direct), "Different history windows")
    return out


def calendar(days, axis, states):
    require(days == sorted(set(days)) and len(days) == 2674 and len(axis) == len({a[0] for a in axis}) == 3086,
            "Changed listing grid")
    cuts = np.array([i for i, v in calendar_slots(days).items() if v == "month_end"], dtype=int)
    opened = np.searchsorted(days, [a[1] for a in axis])
    closed = np.searchsorted(days, [a[2] or "99991231" for a in axis])
    grid = np.arange(len(days))[:, None]
    require(np.array_equal(states > OFF, (grid >= opened) & (grid < closed)), "Discontinuous identity")
    live = states[cuts] > OFF
    listed = np.array([date.fromisoformat(r[1]).toordinal() for r in axis])
    elapsed = np.array([date.fromisoformat(days[i]).toordinal() for i in cuts])[:, None] - listed
    mature = live & (elapsed >= 365)
    month = states[cuts]
    quoted = np.isin(month, [POSITIVE, ZERO, BASIC, QUOTE_CONFLICT])
    require(live.sum() == 266050 and mature.sum() == 253720 and (mature & quoted).sum() == 239754,
            "Different observation population")
    return cuts, opened, {"all": live, "mature": mature, "mature_quoted": mature & quoted,
                          "mature_unquoted": mature & ~quoted}


def history(states, flags, cuts, width):
    require(states.shape == flags.shape and states.dtype == np.uint8 and flags.dtype == np.uint16 and np.all(flags < 1024) and
            np.all(states < len(LABELS)), "Unknown activity class or flag shape")
    counts = {name: counted(states == i, cuts, width) for i, name in enumerate(LABELS)}
    require(np.all(sum(counts.values()) == width), "Overlapping daily classes")
    checked = {name: counted((flags & bit) != 0, cuts, width) for name, bit in FLAGS.items()}
    original = counts["outside"] + counts["listing_gap"] + counts["invalid_basic"]
    missing = original + counts["unsupported_halt"] + counts["disputed_quote"]
    current = states[cuts]
    reported = np.isin(current, [POSITIVE, ZERO, HALT])
    positive = counts["quoted_positive"] > 0
    complete = missing == 0
    zero = complete & ~positive
    rate_issues = (checked["rate"] + checked["unmeasured"]) > 0
    return counts, checked, dict(adapter=original == 0, complete=complete, incomplete=~complete,
                                  issue_at_cutoff=~reported, only_in_history=~complete & reported,
                                  any_positive=complete & positive, zero_only=zero,
                                  all_halts=counts["confirmed_zero"] == width,
                                  zero_with_quote=zero & (counts["quoted_zero"] > 0),
                                  rate_on_complete=complete & rate_issues,
                                  rate_on_positive=complete & positive & rate_issues,
                                  separate_failures=(counts["outside"] > 0).astype(int)
                                  + (counts["listing_gap"] > 0) + (counts["invalid_basic"] > 0)
                                  + (counts["unsupported_halt"] > 0) + (counts["disputed_quote"] > 0) > 1)


def describe(counts, checked, masks, group):
    total = int(group.sum())
    flags = {k: int(np.count_nonzero(v & group)) for k, v in masks.items()}
    require(flags["complete"] + flags["incomplete"] == total
            and flags["issue_at_cutoff"] + flags["only_in_history"] == flags["incomplete"]
            and flags["any_positive"] + flags["zero_only"] == flags["complete"]
            and flags["all_halts"] + flags["zero_with_quote"] == flags["zero_only"],
            "Window totals do not reconcile")
    return dict(n=total, windows=flags,
                sources={k: int(np.count_nonzero(v[group])) for k, v in counts.items()},
                controls={k: int(np.count_nonzero(v[group])) for k, v in checked.items()},
                slots={k: int(v[group].sum()) for k, v in counts.items()})


def evidence(days, axis, states, flags):
    controls = control_summary(days, axis, states, flags)
    require(pin(controls) == DAILY_PIN, "Different source precision, zero or missing masks")
    cuts, opened, groups = calendar(days, axis, states)
    mature = groups["mature"]
    records, sections, both = [], {}, {}
    for width in (20, 250):
        counts, checked, masks = history(states, flags, cuts, width)
        durations = np.clip(cuts[:, None] + 1 - opened, 0, width)
        require(np.array_equal(counts["outside"][groups["all"]], (width - durations)[groups["all"]]),
                "Pre-listing days confused with trading gaps")
        sections[str(width)] = {k: describe(counts, checked, masks, group) for k, group in groups.items()}
        subset = mature & (counts["outside"] > 0)
        sections[str(width)]["short_sessions"] = dict(sorted(Counter(str(v) for v in durations[subset]).items()))
        both[width] = masks
        exceptions = mature & (masks["incomplete"] | masks["zero_only"] | (checked["rate"] > 0)
                               | (checked["unmeasured"] > 0) | (checked["bar_under_master"] > 0)
                               | (checked["basic_under_master"] > 0))
        for i, j in zip(*np.where(exceptions), strict=True):
            records.append([width, days[cuts[i]], axis[j][0], int(states[cuts[i], j]),
                            {k: int(v[i, j]) for k, v in counts.items() if v[i, j]},
                            {k: int(v[i, j]) for k, v in checked.items() if v[i, j]}])
    early, long = both[20], both[250]
    require(not np.any(long["complete"] & ~early["complete"]), "Inconsistent nesting")
    pairs = {}
    for name, selection in groups.items():
        pair = dict(short_only_missing=int((selection & early["incomplete"] & long["complete"]).sum()),
                    both_missing=int((selection & early["incomplete"] & long["incomplete"]).sum()),
                    long_only_missing=int((selection & early["complete"] & long["incomplete"]).sum()),
                    long_zero=int((selection & long["zero_only"]).sum()),
                    short_zero_long_positive=int((selection & early["zero_only"] & long["any_positive"]).sum()),
                    both_positive=int((selection & early["any_positive"] & long["any_positive"]).sum()))
        require(sum(pair.values()) == selection.sum(), "Unclassified windows")
        pairs[name] = pair
    checks = {k: int(np.count_nonzero(((flags[cuts] & v) != 0) & mature)) for k, v in FLAGS.items()}
    noteworthy = (((flags & (RATE | FLOAT | TOTAL | UNKNOWN | BAR_KEY | BASIC_KEY)) != 0)
                  | np.isin(states, [ZERO, BASIC, HALT_CONFLICT, QUOTE_CONFLICT]))
    exceptions = [[days[i], axis[j][0], int(states[i, j]), int(flags[i, j])]
                  for i, j in zip(*np.where(noteworthy), strict=True)]
    return dict(daily=controls, controls_at_cutoff=checks, pairs=pairs, groups=sections, records=records,
                exceptions=exceptions,
                holdout_locked=True, outcomes_examined=False, strategy_input_approved=False, input_changes=0)


def report(base, progress=False, save=False):
    packet = evidence(*scan(base, progress))
    require(pin(packet) == REGISTER, "Changed source window report")
    if save:
        persist(base / AREA / "review", packet)
    return dict(proof=REGISTER, daily=DAILY_PIN, records=len(packet["records"]), mature=packet["pairs"]["mature"],
                results={k: v["mature"]["windows"] for k, v in packet["groups"].items()}, input_changes=0,
                strategy_input_approved=False, outcomes_examined=False, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
