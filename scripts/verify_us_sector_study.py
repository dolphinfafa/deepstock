"""Audit persisted fills, holdings, claims and monthly inference without invoking a simulator."""
from collections import defaultdict
import json
import math

import numpy as np
import pandas as pd

from scripts import run_us_sector_study as study


def check(condition, name):
    if not condition:
        raise ValueError("Sector audit mismatch: " + name)


def close(a, b, name):
    check(math.isclose(a, b, abs_tol=1e-7, rel_tol=1e-11), name)


def cash_replay(panel, actions, rows, spec, case, record, groups):
    """Rebuild NAV from observed fills with separate event-date liabilities."""
    cfg = spec["execution"]
    child = spec["child_only"]
    child_sale = spec["distributions"]["child_delayed_sale" if case == "delayed_stress" else "child_sale"]
    tier = "stress" if case in ("stress", "delayed_stress") else "base"
    fraction_px = 100 if case == "high_fraction" else 0
    sessions = [str(d) for d in panel.dates.date]
    dates = sessions[rows[0]:rows[-1]+2]
    check(record["daily_dates"] == dates and record["open_dates"] == [sessions[t+1] for t in rows],
          "calendar")
    holdings = {s: 0 for s in panel.symbols}
    index = {s: i for i, s in enumerate(panel.symbols)}
    fills, unpaid, ex = defaultdict(list), [], defaultdict(list)
    for action in actions:
        ex[str(action.ex)].append(action)
    for item in record["fills"]:
        fills[item["date"]].append(item)
    openings = {t + 1: k for k, t in enumerate(rows)}
    cash, cost, previous, boundary = cfg["capital"], 0., cfg["capital"], []
    shortfalls = []
    for k, day in enumerate(dates):
        t = k + rows[0]
        op, cl = panel["open"][t], panel["close"][t]
        for a in ex[day]:
            if holdings[a.symbol]:
                unpaid.append((a, a.per_share * holdings[a.symbol]))
        for a, amount in unpaid.copy():
            if day > str(a.payable):
                if a.child:
                    holdings[child] += int(amount)
                    cash += float(amount % 1) * fraction_px
                else:
                    cash += float(amount)
                unpaid.remove((a, amount))

        def values(px):
            due = sum(float(q) * (px[index[a.child]] if a.child else 1.) for a, q in unpaid)
            return cash + due + sum(n * px[index[s]] for s, n in holdings.items() if n), due

        desired = holdings.copy()
        if t in openings:
            j = openings[t]
            if j < len(groups):
                boundary.append(values(op)[0])
                active = groups[j]
            else:
                active = ()
            for s, i in index.items():
                if s != child:
                    desired[s] = (int(previous / len(active) / (panel["close"][t-1, i] *
                                      (1 + cfg["cost_buffer"]))) if i in active else 0)
        if day == child_sale:
            desired[child] = 0
        order = sorted((desired[s] > holdings[s], s) for s in holdings if desired[s] != holdings[s])
        observed = fills.pop(day, [])
        cursor = 0
        for buy, s in order:
            i = index[s]
            px = float(op[i])
            requested = abs(desired[s] - holdings[s])
            check(requested <= cfg["cap_prior_volume"] * panel["volume"][t-1, i], "capacity")

            def charge(n):
                value = n * px
                commission = min(cfg["order_max_pct"] * value, max(cfg["order_min"], cfg["per_share"] * n))
                fees = 0 if buy else cfg["sec_fee_rate"] * value + min(
                    cfg["finra_taf_max"], cfg["finra_taf_per_share"] * n)
                slip = value * cfg["slippage_bp"][tier] / 10000
                return commission + fees + slip

            quantity = requested
            if buy:
                while quantity and quantity * px + charge(quantity) > cash:
                    quantity -= 1
                if quantity < requested:
                    shortfalls.append((day, s, requested - quantity))
            if not quantity:
                continue
            check(cursor < len(observed), "missing fill")
            f = observed[cursor]
            cursor += 1
            check(f["symbol"] == s and f["shares"] == quantity and f["side"] == ("buy" if buy else "sell"),
                  "fill order, direction or units")
            close(f["price"], px, "raw opening")
            fee = charge(quantity)
            close(sum(f[k] for k in ("commission", "fees", "slippage", "taxes")), fee, "fee")
            cost += fee
            signed = quantity if buy else -quantity
            holdings[s] += signed
            cash -= signed * px + fee
            check(cash >= -1e-7 and holdings[s] >= 0, "borrowing")
        check(cursor == len(observed), "extra fill")
        previous, credit = values(op if day == dates[-1] else cl)
        close(previous, record["nav"][k], "wealth")
        close(credit, record["receivable"][k], "receivables")
        close(cash, record["cash"][k], "cash")
    check(not fills and not unpaid and not any(holdings.values()), "liquidation")
    check(shortfalls == [(r["date"], r["symbol"], r["shares"]) for r in record["expired"]], "partial buys")
    boundary.append(cash)
    check(np.allclose(boundary, record["open_nav"], atol=1e-7, rtol=1e-11), "opening NAV")
    return np.array(boundary), cost


def audit(record, saved, panel, actions, rows, spec):
    all_names = tuple(panel.symbols.get_loc(s) for s in spec["universe"])
    proxy = (panel.symbols.get_loc(spec["reference"]),)
    monthly = pd.DataFrame(panel.total_return_price()[:, all_names], columns=spec["universe"],
                           index=panel.dates).groupby(panel.dates.to_period("M")).last()
    scores = monthly.shift(1) / monthly.shift(12)
    picks = []
    for t in rows[:-1]:
        score = scores.loc[panel.dates[t].to_period("M")]
        winners = sorted(spec["universe"], key=lambda s: (-score[s], s))[:3]
        picks.append(sorted(int(panel.symbols.get_loc(s)) for s in winners))
    check(picks == saved["decisions"], "historical offsets or ranking")
    groups = {"rotation": picks, "equal": [all_names] * len(picks), "spy": [proxy] * len(picks)}
    result = record["result"]
    base = {}
    count = 0
    for case in spec["gates"]["positive_cagr_edge_vs_both"]:
        for name, selections in groups.items():
            path = saved["books"][case][name]
            boundaries, cost = cash_replay(panel, actions, rows, spec, case, path, selections)
            summary = result["comparisons"][case][name]
            close(boundaries[-1], summary["final_usd"], "terminal value")
            close(cost, summary["cost_usd"], "total cost")
            close((boundaries[-1] / boundaries[0]) ** (12 / len(picks)) - 1, summary["cagr"], "growth")
            if case == "base":
                base[name] = np.diff(boundaries) / boundaries[:-1]
            count += len(path["nav"])
    x = base["rotation"] - base["equal"]
    n = len(x)
    error = x - x.mean()
    lags = spec["gates"]["hac_lags"]
    variance = error @ error + sum(2 * (1 - k / (lags + 1)) * (error[k:] @ error[:-k])
                                  for k in range(1, lags + 1))
    t_stat = x.mean() / math.sqrt(variance / (n * (n - 1)))
    close(t_stat, result["primary"]["hac_t"], "HAC t")
    close(x.mean() * 12, result["primary"]["arithmetic_excess_pa"], "annual excess")
    draws = np.array(saved["matched_scores"])
    check(len(draws) == spec["controls"]["draws"] and np.isfinite(draws).all(), "null count")
    close(np.quantile(draws, .95), result["matched"]["p95"], "null hurdle")
    close(np.mean(draws < x.mean() * 12), result["matched"]["percentile"], "null percentile")
    check(len(saved["static_scores"]) == 84, "static triples")
    return dict(books=12, account_dates=count, monthly_intervals=n, matched_controls=len(draws),
                static_triples=len(saved["static_scores"]), verified=True)


if __name__ == "__main__":
    row = study.verify()
    _, (panel, actions, _, rows) = study.admission_check()
    saved = json.loads((study.OUTPUT / "evidence.json").read_bytes())
    print(json.dumps(audit(row, saved, panel, actions, rows, study.admission.policy())))
