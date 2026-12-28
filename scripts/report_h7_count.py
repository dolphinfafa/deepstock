"""Count independent Form 4 purchase clusters, with no outcome or sealed dates."""
from bisect import bisect_right
from hashlib import sha256
from pathlib import Path
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
import json
import re

from deepstock.strategies.us.sec_events import history, sessions
from scripts.prepare_h7_ranges import read, sources
from scripts.prepare_h7_count import preserve


def independent(rows):
    """One trigger per acceptance. Do not recycle transactions or queue suppressed signals."""
    by_company = defaultdict(list)
    for r in rows:
        by_company[r["issuer"]].append(r)
    raw, chosen = [], []
    for issuer, trades in by_company.items():
        earlier, used = [], set()
        free = 0
        for r in sorted(trades, key=lambda t: (t["public"], t["stamp"], t["key"])):
            matches = [p for p in earlier if p["buyer"] != r["buyer"] and
                       abs((r["day"] - p["day"]).days) <= 30 and (r["public"] - p["day"]).days <= 45]
            earlier.append(r)
            event = (r["entry"], issuer, r["key"])
            if matches and r["eligible"]:
                raw.append(event)
            if r["entry"] < free:
                used.add(r["key"])
                continue
            if not r["eligible"]:
                continue
            partner = next((p for p in reversed(matches) if p["key"] not in used), None)
            if partner is not None:
                used.update([partner["key"], r["key"]])
                chosen.append(event)
                free = r["entry"] + 20
    return raw, chosen


def summary(events, dates):
    n = len(events)
    issuers = Counter(c for _, c, _ in events)
    months = Counter(dates[i].isoformat()[:7] for i, _, _ in events)
    occupancy = Counter(t for i, _, _ in events for t in range(i, i+20))
    neighbors = sum(k*(k-1) for k in occupancy.values()) / (20 * max(n, 1))
    eff = {str(rho):round(n/(1+neighbors*rho), 2) for rho in (0, .02, .05)}
    return dict(events=n, issuers=len(issuers), months=len(months), effective=eff,
                peak_month=max(months.values(), default=0), peak_issuer=max(issuers.values(), default=0),
                years=dict(sorted(Counter(dates[i].year for i, _, _ in events).items())))


def ceiling(intervals, clocks, forms, dates):
    """Upper limit with all P rows, ambiguity admitted, no consumption of earlier evidence."""
    by_cik = defaultdict(list)
    for acc, r in forms.items():
        issuer = r["cik"]
        _, filed, _, stamp = clocks[issuer+":"+acc]
        accepted = history.bulk_acceptance_to_utc(stamp, "utc")
        public = max(date.fromisoformat(filed), accepted.astimezone(sessions.NEW_YORK).date())
        owners = set(owner for owner, role in r["owners"] if "Officer" in role or "Director" in role)
        if not owners:
            continue
        for d in {t[0] for t in r["tx"]}:
            day = date.fromisoformat(d)
            if 0 <= (public-day).days <= 45:
                by_cik[issuer].append((public, day, acc, owners))
    events = []
    for c, purchases in by_cik.items():
        free, previous = 0, []
        for public, day, acc, owners in sorted(purchases):
            i = bisect_right(dates, public)
            possible = any(len(p | owners) >= 2 and k != acc and abs((d-day).days) <= 30
                           and (public-d).days <= 45 for d,k,p in previous)
            previous.append((day,acc,owners))
            if (possible and public.year >= 2015 and free <= i and i+20 <= len(dates)
                    and any(a <= dates[i].isoformat() <= b for a,b,_ in intervals[c])):
                events.append((i,c,acc))
                free = i+20
    return summary(events, dates)


def screening(registration):
    if sha256(registration).hexdigest() != '433db1c24cc829803ff61b8e0d4f7a6a9ac50c54e78aeac8d583863fb8adfbe1':
        raise ValueError('Different H7 registration')
    intervals, clocks, forms = sources()
    daily = read("ranges", "bba4e5bbc9edec380351f8aaaac2dd561b3741c7e20a8b649241fecac3c21af8")
    dates = sessions.sessions_between(date(2015,1,1), date(2024,12,31))
    report = Counter(filings=len(forms))
    pending = []
    for acc, r in forms.items():
        c = r["cik"]
        issuer, filed, form, stamp = clocks[c+":"+acc]
        if [issuer, filed, form] != [c, r["filed"], r["form"]]:
            raise ValueError("Different SEC issuer, form or filing day")
        accepted = history.bulk_acceptance_to_utc(stamp, "utc")
        public = max(date.fromisoformat(filed), accepted.astimezone(sessions.NEW_YORK).date())
        entry = bisect_right(dates, public)
        if entry + 20 > len(dates):
            report["outside_end"] += 1
            continue
        eligible = public.year >= 2015 and any(a <= dates[entry].isoformat() <= b for a,b,_ in intervals[c])
        people = {owner for owner, role in r["owners"] if "Officer" in role or "Director" in role}
        if not people:
            report["ten_percent_only" if any("TenPercentOwner" in t for _,t in r["owners"]) else "other"] += 1
            continue
        notes = " ".join(r["notes"]).lower()
        if re.search(r"dividend reinvest|reinvestment of dividends|purchased? (?:directly )?from the (?:issuer|company)|public offering|private placement", notes):
            report["excluded_footnote"] += 1
            continue
        if form == "4/A":
            report["amendments"] += 1
        for t, title, qty, price, direct in r["tx"]:
            day = date.fromisoformat(t)
            if not 0 <= (public-day).days <= 45:
                report["bad_age"] += 1
                continue
            if not re.search(r"common|ordinary|class [a-z] (?:stock|shares)", title, re.I) or re.search(
                    r"preferred|option|warrant|stock unit|swap|debenture|convertible", title, re.I):
                report["other_security"] += 1
                continue
            try:
                size, value = Decimal(qty), Decimal(price)
                if size <= 0 or value <= 0:
                    raise InvalidOperation
            except (InvalidOperation, ValueError, TypeError):
                report["bad_price_or_size"] += 1
                continue
            flags = []
            if len(r["owners"]) != 1 or not all(people):
                flags.append("joint")
            if direct != "D" and re.search(r"spouse|wife|husband|trust|fund", notes):
                flags.append("related")
            if re.search(r"private|10b5|trading plan|purchase plan|negotiated", notes):
                flags.append("plan_or_private")
            symbols = [s for a,b,s in intervals[c] if a <= t <= b]
            band = daily.get(symbols[0],{}).get(t) if len(symbols)==1 else None
            if not band or not band[0] <= float(value) <= band[1]:
                flags.append("range")
            pending.append(dict(entry=entry, issuer=c, key=(acc, t, str(size), str(value)), buyer=min(people),
                                stamp=accepted, public=public, day=day, price=value, size=size, flags=flags,
                                eligible=eligible, amendment=form=="4/A"))
    strict, wide, seen, same = [], [], set(), defaultdict(set)
    for r in sorted(pending, key=lambda v:(v["public"],v["stamp"],v["key"])):
        key = r["issuer"], r["day"], r["price"]
        tx = (*key, r["buyer"], r["size"])
        if tx in seen:
            report["duplicate"] += 1
            continue
        seen.add(tx)
        if same[key] - {r["buyer"]}:
            r["flags"].append("shared_price")
        same[key].add(r["buyer"])
        report.update(r["flags"])
        if not r["flags"]:
            strict.append(r)
        wide.append(r)
    output = dict(screen=report, returns=False, ceiling=ceiling(intervals, clocks, forms, dates))
    for label, rows in [("strict",strict),("inclusive",wide)]:
        raw, kept = independent(rows)
        dist = Counter(c for _, c, _ in kept)
        by_year = Counter((dates[i].year,c) for i,c,_ in kept)
        preserve(label+"-first-window-issuer-counts",[[y,c,n] for (y,c),n in sorted(by_year.items())])
        output[label] = dict(summary(kept,dates), raw_triggers=len({k[0] for _,_,k in raw}),
                             purchases=len(rows), distinct_issuers=len(dist))
    policy = json.loads(registration)
    output["below_minimum_even_without_discount"] = output["ceiling"]["events"] < policy["min_effective"]
    print(json.dumps(output, sort_keys=True))


if __name__ == "__main__":
    screening(Path("config/h7_count_v1.json").read_bytes())
