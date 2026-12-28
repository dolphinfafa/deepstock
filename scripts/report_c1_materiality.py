"""Development-only C1 selection sensitivity. Nothing here values a position or authorizes a trade."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

from deepstock.research.portfolio.adapters.cn import CODE_CHANGES
from deepstock.research.portfolio.construct import BookRule, select
from scripts.prepare_c1_review import CACHE, ROOT, calendar, masks, require
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_dated_repairs import AREA, REGISTER, load
from scripts.report_cn_monthly_dated_flags import ROOT as FLAGS, PROOF as DATES
from scripts.report_cn_monthly_source_register import ROOT as SOURCE, PROOF as QUESTIONS, grid
from scripts.report_cn_turnover_windows import OFF, HALT, POSITIVE, ZERO

POLICY = "d394588c0fe93cba729bb81944081d0b27d83bd896bb03460613744d13869e2c"
PINS = {"market": "33875489736120c3a02b583472f3543573fa8811a1065ab66a57e80cbde802ed",
        "income": "edf61bb70ede4fa1f451c452fefdf11e689e28eb334b0fae004d29da9e2feb10"}


def read(name):
    p = CACHE / (name+".npz")
    require(sha256(p.read_bytes()).hexdigest() == PINS[name], "Changed development input")
    with np.load(p, allow_pickle=False) as f:
        return dict(f)


def turnover(rates, states):
    require(len(rates) == 250 and rates.shape == states.shape, "Wrong exchange window")
    traded = (states == POSITIVE) | (states == ZERO)
    usable = (traded | (states == HALT) | (states == OFF)).all(axis=0)
    valid = np.isfinite(rates) & (rates >= 0)
    usable &= (~traded | valid).all(0)
    observed = np.where(traded & valid, rates, 0.)
    n, m = traded[-20:].sum(0), traded.sum(0)
    numerator = observed[-20:].sum(0) * m
    denom = observed.sum(0) * n
    ok = (n >= 15) & (m >= 120) & (denom > 0)
    return np.divide(numerator, denom, out=np.full(denom.shape, np.nan), where=ok), usable


def inputs():
    days, axis, states, _, _ = masks(ROOT)
    cuts, _, groups = calendar(days, axis, states)
    dates = [days[i] for i in cuts]
    require(len(dates) == 108 and dates[-1] == "20201130", "Wrong development dates")
    ix, jx = {d:i for i,d in enumerate(dates)}, {a[0]:j for j,a in enumerate(axis)}
    def key(r):
        return ix[r["cutoff"]], jx[r["issuer"]]
    fields = read("market")
    fin = read("income")
    primary, alt = fin["primary"], fin["supplement"]
    normal = np.zeros_like(primary, bool)
    unknown, sources, confirmed = (normal.copy() for _ in range(3))
    for code, cut, status, _, _, _, _, _, risk in grid(ROOT)["entries"]:
        k = ix[cut], jx[code]
        normal[k], unknown[k] = risk == 1, risk == 0
        confirmed[k] = status == "original_complete"
    confirmed &= np.isfinite(primary) & (primary == alt)
    repaired = confirmed.copy()
    for r in load(ROOT / AREA / "repairs", REGISTER)["records"]:
        if r["strong_columns"] and not r["cautions"] and r["status"] in ("two_readers", "manual"):
            k = ix[r["cutoff"]], jx[r["code"]]
            require(amount(int(alt[k])) == r["documentary_sum"], "Wrong documentary amount")
            repaired[k] = True
    for r in load(ROOT / SOURCE / "register", QUESTIONS)["records"]:
        if r["group"] == "market":
            sources[key(r)] = True
    flagged = np.zeros_like(normal)
    for r in load(ROOT / FLAGS / "later", DATES)["records"]:
        if set(r["flags"]) & {"dispute", "band"}:
            flagged[key(r)] = True
    ratio, known = map(np.stack, zip(*(turnover(fields["rates"][i-249:i+1], states[i-249:i+1]) for i in cuts)))
    basic = groups["mature_quoted"] & np.isfinite(fields["close"]) & (fields["floating"] > 0)
    strict = basic & normal & ~sources
    broad = basic & (normal | unknown)
    good = np.isfinite(ratio) & (fields["total"] > 0) & np.isfinite(alt)
    names = np.tile(list(jx), (len(cuts), 1))
    for old, (current, effective) in CODE_CHANGES.items():
        names[np.array(dates) < effective, jx[current]] = old
    return dict(strict=strict, broad=broad, original=good & known & confirmed,
                fixed=good & known & repaired, good=good, dated=good & known, names=names, floating=fields["floating"],
                close=fields["close"], ep=alt / fields["total"], ratio=ratio, flags=flagged,
                restated=fin["restated"] / fields["total"], status_unknown=unknown & basic)


def path(x, allow, repaired=True, restated=False, roles=("A","E")):
    use = np.where(allow, x["broad"], x["strict"])
    good = np.where(allow, x["good"], x["fixed" if repaired else "original"])
    ep = x["ep"]
    if restated:
        ep = np.where(np.isfinite(x["restated"]), x["restated"], ep)
    barrier = np.nanquantile(np.where(use, x["floating"], np.nan), .30, axis=1)
    common = use & (x["floating"] > barrier[:, None]) & good
    result = {}
    for capped in [False, True]:
        group = [k for k in roles if (k in "BDE") == capped]
        if not group:
            continue
        mask = common & (x["close"] <= 25) if capped else common
        def ranks(v):
            return pd.DataFrame(np.where(mask, v, np.nan)).rank(axis=1).to_numpy()
        score = ranks(ep) + ranks(-x["ratio"])
        for role in group:
            n = 100 if role in "AB" else 20
            require((mask.sum(1) >= n).all(), "Insufficient names")
            seq = np.zeros_like(mask)
            for i in range(len(mask)):
                seq[i] = select(score[i], mask[i], x["names"][i], seq[i-1] if i else np.zeros(mask.shape[1], bool), BookRule(n, 2*n))
            result[role] = seq
    return result


def moves(p):
    previous = np.vstack([np.zeros_like(p[:1]), p[:-1]])
    return p & ~previous, previous & ~p


def difference(p, q):
    delta = p & ~q
    by_month = delta.sum(1)
    return dict(slots=int(delta.sum()), peak=int(by_month.max()), months=int((by_month > 0).sum()),
                issuers_displaced=int(delta.any(0).sum()),
                changed_transitions=sum(int((a ^ b).sum()) for a,b in zip(moves(p), moves(q))))


def review(policy):
    x = inputs()
    report = dict(real_returns=False, admission=False, development_months=108,
                  repaired_components=int((x["fixed"] & ~x["original"]).sum()))
    strict, other = path(x, False, roles="ABCDE"), path(x, True)
    prior, revised = path(x, False, repaired=False), path(x, False, restated=True)
    for key in strict:
        e, s = moves(strict[key])
        report[key] = dict(target_slots=int(strict[key].sum()), entries=int(e.sum()), exits=int(s.sum()),
                           disputed_entry_windows=int((x["flags"] & e).sum()),
                           disputed_exit_windows=int((x["flags"] & s).sum()))
    for key in other:
        alt = other[key]
        report[key].update(before=difference(prior[key], alt), after=difference(strict[key], alt),
                           restatement=difference(strict[key], revised[key]),
                           alternative_disputed_exit_windows=int((moves(alt)[1] & x["flags"]).sum()),
                           extra_direct_evidence=int((alt & ~x["fixed"]).sum()),
                           unknown_status=int((alt & x["status_unknown"]).sum()))
    random = np.random.default_rng(policy["seed"])
    counts = {k: [] for k in other}
    for _ in range(policy["random_arms"]):
        variant = path(x, random.random(x["strict"].shape[1]) < .5)
        for key in other:
            counts[key].append(difference(strict[key], variant[key]))
    for key, results in counts.items():
        slots, peak = policy["slots"][key]
        passed = lambda r: r["slots"] <= slots and r["peak"] <= peak
        report[key].update(random_pass=sum(map(passed, results)), draws=len(results),
                           random_median=float(np.median([r["slots"] for r in results])),
                           within_limits=passed(report[key]["after"]) and np.mean(list(map(passed,results))) >= .95)
    sample = np.argwhere(strict["E"])[np.random.default_rng(policy["audit_seed"]).choice(2160, 100, replace=False)]
    report["audit"] = dict(draw=sha256(sample.astype("<i8").tobytes()).hexdigest(),
                           unique_issuers=len(set(sample[:,1])), unique_months=len(set(sample[:,0])),
                           complete=False)
    return report


def main(raw):
    require(sha256(raw).hexdigest() == POLICY, "Wrong amendment")
    print(json.dumps(review(json.loads(raw)), sort_keys=True))


if __name__ == "__main__":
    main(Path("config/cn_monthly_c1_v2.json").read_bytes())
