"""Secondary C1 evidence from fixed title exceptions, offerings, adjustments and thousand-yuan statements."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import FOLDER, NOTES, claims, locations
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_advanced_notices import ALLOCATION, COMPARATIVE, review
from scripts.cn_prior_text import cached
from scripts.cn_public_reports import pin, resolve
from scripts.report_cn_statement_evidence import require

SPECIAL = {
    "server": "2f69132216e39ac28f4feacd023363bccec99c9267cd881c11946d80a1491795",
    "previous": "c9c2b3a5677009696feaacaf8b3ab5b26147f4cf4e4e9533269a7c66701b1614",
    "additional": "8e9b64775ebf585230be28dedc5ee2bc9838c4e54883203849dd24fe2f2e5e35",
}


def measure(base, scope, cache):
    data = {}
    stores = locations(base, scope)
    for path, (period, code, _) in sorted(claims(base, scope).items()):
        key = path.split("/")[-1].split(".")[0]
        if key not in {*NOTES, *ALLOCATION, COMPARATIVE}:
            continue
        file, digest = resolve(path, stores)
        pages, proof = cached(file, digest, cache)
        data[path] = review(path, pages, code, period, proof, file=file)
        require(resolve(path, stores) == (file, digest), "Different source after review")
    return data


def archived(scope, data):
    require(pin(data) == SPECIAL[scope], "Different supplementary evidence")
    return dict(scope=scope, records=data, strategy_input_approved=False, outcomes_examined=False,
                input_changes=0, holdout_locked=True)


def report(base, scope, cache, *, save=False):
    data = measure(base, scope, cache)
    packet = archived(scope, data)
    key = pin(packet)
    if save:
        require(persist(base / FOLDER / "special", packet) == key, "Inconsistent private evidence")
    return dict(proof=key, content=SPECIAL[scope], scope=scope, documents=len(data), topics=Counter(r["topic"] for r in data.values()),
                strategy_input_approved=False, outcomes_examined=False, input_changes=0, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scope", choices=sorted(SPECIAL))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
