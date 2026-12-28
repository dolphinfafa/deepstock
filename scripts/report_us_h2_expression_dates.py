"""Keep the original H2 uses while separately auditing dated phrases and same-office attachments."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from scripts.report_us_h2_quote_owner import RESULT as PRIOR, inspect as earlier
from scripts.us_h2_expression_dates import (
    AREA, GUARDS, OWNER, POSITIONS, PROOF as DATES, RECEIPTS, ROLES, ROOT, STUDY, load, persist, pin, require, stats,
)


RESULT = "44a56b497962aabd73f66054fb9b6091a1cff22e8243459f8f11ff9ffadd604a"


def same(values, baseline):
    require([v["syntax"] for v in values] == [v["syntax"] for v in baseline], "Different direct expression")
    for new, old in zip(values, baseline, strict=True):
        require(new["effective"] == old["flags"]["effective"]
                and any(m["after_marker"] and m["quality"] != "year_only" for m in new["mentions"])
                == old["flags"]["effective_date"], "Changed effective marker or date")
        require(not (new["common"] or new["conflict"]) or new["both_dated"], "Unsupported exhibit agreement")


def joined(old, new):
    require(old["filing"] == new["filing"], "Changed original filing")
    for kind in ("section", "body"):
        for key in ROLES:
            same(new["scope"][kind][key], old["scope"][kind][key])
    seen, uses = set(), []
    for record in old["records"]:
        i, office = record["question"], record["office"]
        require(type(i) is int and 0 <= i < len(new["questions"]), "Unverified quote index")
        claim = new["questions"][i]
        require(claim["location"] == record["location"] and claim["status"] == record["status"],
                "Changed quotation")
        seen.add(i)
        metadata = dict(question=i, role=office, status=record["status"], location=record["location"])
        if "expressions" in record:
            require(office in ROLES and record["status"] == "unique", "Unsupported direct grammar")
            selected = claim["offices"][office]
            same(selected, record["expressions"])
            metadata.update(timing=selected, **{name: record[name] for name in
                            ("named", "paired", "earlier", "headline", "corroborating")})
        uses.append(metadata)
    require(seen == set(range(len(new["questions"]))), "Lost quotation")
    return dict(filing=new["filing"], chronology=new["chronology"], uses=uses)


def inspect(root):
    base = root / "artifacts/research" / AREA
    original = load(base / "quote-owner-check", PRIOR)
    facts = load(base / "quote-dates", DATES)
    require(original == earlier(root) and facts["host"] == "quantitative"
            and facts["inputs"] == [OWNER, POSITIONS, STUDY, RECEIPTS], "Changed source or wording")
    data = [joined(a, b) for a, b in zip(original["records"], facts["records"], strict=True)]
    require(len(data) == 117 and sum(len(v["uses"]) for v in data) == 230, "Different coverage")
    return dict(host="server", inputs=[PRIOR, DATES], records=data, **GUARDS)


def counts(packet):
    total = Counter()
    direct, named, linked = [], [], []
    for group in packet["records"]:
        total["report_"+group["chronology"]] += 1
        for row in group["uses"]:
            total["uses"] += 1
            if row["role"]:
                total[row["role"]] += 1
            if rows := row.get("timing"):
                total["direct"] += 1
                total[row["role"]+"_direct"] += 1
                direct.extend(rows)
                if row["named"]:
                    named.extend(rows)
                if row["paired"]:
                    linked.extend(rows)
                for item in rows:
                    if item["attached"]:
                        total.update("attached_"+k for k in ("named", "paired", "earlier", "headline", "corroborating")
                                     if row[k])
    return dict(total=total, grammar=stats(direct), named=stats(named), linked=stats(linked))


def report(root=ROOT, *, save=False):
    data = inspect(root)
    require(pin(data) == RESULT, "Changed wording or assignment")
    if save:
        persist(root / "artifacts/research" / AREA / "quote-dates-check", data)
    return dict(proof=RESULT, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
