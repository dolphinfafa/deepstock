"""Check the one previously archived 000155 full report relevant to the introduction review."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.capture_cn_advanced_documents import observation
from scripts.cn_public_reports import resolve
from scripts.report_cn_advanced_covers import read_rows
from scripts.report_cn_other_readings import DEFAULT, SAFETY, persist, pin, require, stores
from scripts.report_cn_prior_links import validate

FOLDER = "cn-primary-anchors-20261228"
EXISTING = "cd1bacd576bd59aaa92fcb4b2a4a3b423ea305adeb81a4ea78b6c559bb42d174"
SOURCE = "61f814d6f1db32f511d048d90cf89a594d247f9edebba244fc052882664e4ce9"
OLD = "finalpage/2011-04-01/59214223.PDF"
ITEM = dict(path=OLD, code="000155", organization="gssz0000155", kb=1095,
            period="20101231", day="20110401", role="full")
UNREAD = "29cfd856e044993496124507903828386e608d6a4c17bfa93c47fe79505167b1"
KEYS = "f3355a49b751a34a8e7e12463c93aa5d087e093fa202dca30fdfea9f8a3f2673"
NAMES = [
    "finalpage/2010-02-27/57632377.PDF",
    "finalpage/2010-08-11/58287388.PDF",
    "finalpage/2011-04-01/59214223.PDF",
    "finalpage/2010-08-11/58286893.PDF",
    "finalpage/2011-02-19/59019311.PDF",
    "finalpage/2011-07-30/59747572.PDF",
    "finalpage/2013-04-27/62439713.PDF",
    "finalpage/2014-04-28/63928122.PDF",
    "finalpage/2014-08-16/1200132785.PDF",
    "finalpage/2014-04-19/63873567.PDF",
    "finalpage/2016-08-30/1202643006.PDF"
]


def original(base):
    roots = stores(base)
    require(len(NAMES) == 11 and pin(NAMES) == KEYS, "Different prior path inventory")
    found = {p: r for p in NAMES if (r := resolve(p, roots))}
    require({p: r[1] for p, r in found.items()} == {OLD: SOURCE}, "Different prior cover assignment")
    ledger = {OLD: observation(*found[OLD])}
    manifest = {OLD: [ITEM["period"], ITEM["code"], ITEM["kb"]]}
    earlier = read_rows("previous", manifest, ledger, roots, pin(manifest))
    doc = earlier["records"][OLD]
    return dict(host="quantitative", subject=ITEM, expected=UNREAD, ledger=ledger,
                record=dict(doc, valid=validate(doc, ITEM), sha=SOURCE), **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = original(base)
    require(pin(packet) == EXISTING, "Earlier reading changed")
    if save:
        persist(base / FOLDER / "existing", packet)
    return dict(proof=pin(packet), status=packet["record"]["status"], valid=packet["record"]["valid"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
