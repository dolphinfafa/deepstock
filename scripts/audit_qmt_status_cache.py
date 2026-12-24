"""Read the retained development status cache offline. No SDK, downloads or panel writes."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path

from deepstock.data.qmt_status import check_cases
from deepstock.data.store import DataQualityError, ROOT, digest
from scripts.probe_cn_status import report


CAPTURE = "capture-311df02a2f344a0aa904330cebfacc47"
CACHE = "data_home/data/SH_XXXXXX_2011_86400000.csv"
PINS = {
    "receipt.json": "84bfed583eca2610ae9473eb6d931ec0f61b28c53b68b4f26774b9a5649e45e4",
    "supervisor.json": "dc47d85bd7850f85d179d5a682ce11575af4049731027f6e733654225262c6fa",
    CACHE: "342db975e2df40972a9fce26831a12ca0b5197f56ea229a5fdcd892d593cc248",
}
# The pinned SDK maps 1/2/3 to ST, *ST and PT. A prior zero is only a code.
LABELS = {"0": "zero_flag", "1": "st", "2": "star_st", "3": "pt"}


def count_flags(cases: dict, raw: bytes) -> dict:
    """Compare only the last recorded change up to each frozen date. Never infer a negative."""
    symbols = set(check_cases(cases))
    last = max(cases)
    if last > "20201231":
        raise DataQualityError("Status cache review is development only")
    changes = defaultdict(list)
    for line in raw.decode("ascii").splitlines():
        fields = line.split(",")
        code = fields[0]
        if code not in symbols:
            continue
        if len(fields) != 5 or fields[1] != code or fields[4]:
            raise DataQualityError("Unexpected QMT status cache fields")
        day, flag = fields[2:4]
        try:
            if len(day) != 8 or not day.isdigit():
                raise ValueError
            datetime.strptime(day, "%Y%m%d")
        except ValueError:
            raise DataQualityError("Invalid QMT status change date") from None
        if day > last:
            continue
        prior = changes[code]
        if flag not in LABELS or (prior and prior[-1][0] >= day):
            raise DataQualityError("Unknown or unordered QMT status change")
        prior.append((day, flag))
    groups = defaultdict(Counter)
    for day, cohorts in cases.items():
        for group, codes in cohorts.items():
            for code in codes:
                known = [x for x in changes.get(code, ()) if x[0] <= day]
                label = "no_record_by_session"
                if known:
                    effective, flag = known[-1]
                    label = "ambiguous_boundary" if effective == day else LABELS[flag]
                groups[group][label] += 1
    return {"symbols_with_changes": len(changes), "changes": sum(map(len, changes.values())),
            "by_group": dict(groups)}


def audit(run: Path) -> dict:
    """Bind the later cache observation separately from the original worker evidence."""
    for name in ("receipt.json", "supervisor.json"):
        if digest(run / name) != PINS[name]:
            raise DataQualityError("Unrecognized QMT diagnostic receipt")
    request = json.loads((run / "request.json").read_bytes())
    cases = request["cases"]
    online = report(run, json.loads((run / "supervisor.json").read_bytes()), cases)
    raw = (run / CACHE).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[CACHE]:
        raise DataQualityError("Unrecognized post-capture status cache")
    comparison = count_flags(cases, raw)
    if any(sum(counts.values()) != online["groups"][group]["cases"]
           for group, counts in comparison["by_group"].items()):
        raise DataQualityError("Status cohort counts differ")
    return {"sample_sha256": online["sample_sha256"], "worker_evidence_sha256": online["evidence_sha256"],
            "worker_symbols_with_ranges": online["symbols_with_ranges"], "post_capture_sha256": PINS[CACHE],
            "cache": comparison, "retrospective_only": True, "announcement_timestamps": False,
            "strategy_input_approved": False, "returns_evaluated": False, "holdout_locked": True}


if __name__ == "__main__":
    print(json.dumps(audit(ROOT / "artifacts/qmt-vip" / CAPTURE), sort_keys=True))
