"""Audit the fixed strict sample and attribute disagreement using the same development caches."""
from collections import Counter, defaultdict
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from deepstock.data.cn_panel import Archive
from scripts.audit_cn_statement_timeline import load_rows, filings, read_revisions, verify_scope
from scripts.capture_cn_panel_inputs import reference, requests_for
from scripts.capture_cn_statement_versions import request
from scripts.cn_release_stream import snapshots, total
from scripts.report_cn_panel_admission import verified_manifests
from scripts.report_cn_comparative_alerts import ISSUER_SHA
from scripts.report_cn_monthly_overlap import EXTRA, EVIDENCE
from scripts.report_c1_materiality import (
    inputs, path, ROOT, POLICY, masks, calendar, require, grid, read, amount, difference,
)
from scripts.capture_cn_panel_inputs import DEFAULT


def audit(raw):
    require(sha256(raw).hexdigest() == POLICY, "Wrong policy")
    x = inputs()
    days, axis, states, _, _ = masks(ROOT)
    cuts, _, _ = calendar(days, axis, states)
    index = {days[k]: i for i,k in enumerate(cuts)}
    symbol = {row[0]:j for j,row in enumerate(axis)}
    strict, alternative = path(x,False), path(x,True)
    sample = np.argwhere(strict["E"])[np.random.default_rng(json.loads(raw)["audit_seed"]).choice(2160,100,replace=False)]
    draw = sha256(sample.astype("<i8").tobytes()).hexdigest()
    require(draw == "c4f5c9981006fb55354b95c9ed6a625c0bff54d2143b7536b4824551791c5c99", "Different sample")
    states_by_key = {(index[r[1]],symbol[r[0]]):r[2] for r in grid(ROOT)["entries"]}
    report = {}
    for arm in ("A","E"):
        alt = alternative[arm]
        causes = Counter(states_by_key[i,j] for i,j in np.argwhere(alt & ~x["fixed"]))
        report[arm] = dict(causes=causes, distinct_direct_issuers=int((alt & ~x["fixed"]).any(0).sum()),
                          earnings_only=difference(strict[arm],path(dict(x,broad=x["strict"],good=x["dated"]),True)[arm]),
                          market_and_risk_only=difference(strict[arm],path(dict(x,good=x["fixed"]),True)[arm]),
                          fiscal_and_activity_only=difference(strict[arm],path(dict(x,broad=x["strict"]),True)[arm]))
    days_by_code = defaultdict(list)
    for i,j in sample:
        days_by_code[axis[j][0]].append(days[cuts[i]])
    original, supp = Archive(DEFAULT), Archive(ROOT / EXTRA.name)
    dates, names, refs = reference(original,"development")
    base, meta = verified_manifests(DEFAULT,"development",["issuers"],dates,names,refs)
    require(dates == days and meta["issuers"]["versions_sha256"] == ISSUER_SHA, "Changed underlying dates")
    added = verify_scope(ROOT / EXTRA.name, "development")
    originals = filings(evidence=ROOT / EVIDENCE.name)
    amendments = read_revisions(originals,evidence=ROOT / EVIDENCE.name)
    totals = read("income")["supplement"]
    checks = Counter()
    for req in requests_for("issuers","development",dates,names):
        c = req.params["ts_code"]
        if req.api != "income" or c not in days_by_code:
            continue
        events, amounts = [], {}
        for api, archive, key, versions in [("1",original,req,base),("5",supp,request(c,"5"),added)]:
            records, version = archive.read(key)
            require(versions[key.key] == version, "Different income receipt")
            events.extend((t,p,d,v) for _,t,p,d,v,_ in load_rows(c,api,records))
            for r in records:
                if r["n_income_attr_p"] is not None and r["f_ann_date"] and r["f_ann_date"] <= "20201231":
                    fen = int(Decimal(str(r["n_income_attr_p"]))*100)
                    amounts[amount(fen)] = fen
        for cut, snap in snapshots(events, sorted(days_by_code[c])):
            parts = snap["joined"]
            require(total(parts,amounts) == totals[index[cut],symbol[c]], "Disagreeing TTM")
            checks["replayed"] += 1
            checks["terms"] += len(parts)
            matched = 0
            for _,period,stamp,token,*_ in parts:
                require(stamp < cut, "Leaked publication")
                key = c,period
                papers = ([originals[key]] if key in originals else []) + amendments.get(key,[])
                if any(p["publication"] == stamp and p["amount_sha256"] == token for p in papers):
                    matched += 1
            checks["dated_terms"] += matched
            checks["all_terms_documented"] += int(matched == len(parts))
    require(checks["replayed"] == 100, "Missing sample checks")
    report["audit"] = dict(checks,draw=draw,admission=False)
    print(json.dumps(report,sort_keys=True))


if __name__ == "__main__":
    audit(Path("config/cn_monthly_c1_v2.json").read_bytes())
