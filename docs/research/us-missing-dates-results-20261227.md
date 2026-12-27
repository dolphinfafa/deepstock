# SEC issuer dates and quarterly versus annual periods

December 27, 2026. The [predeclared review](us-missing-dates-plan-20261227.md)
found four explicit quarter ends in the 8-K results item. None
adds a current periodic filing that could have passed the time
screen. Keep the [original 183 matches and 40 timing candidates](us-periodic-coverage-20261225.md)
in 200 events unchanged. No claim here establishes delivery.

## Original 17 unresolved submissions

All 17 original 8-Ks and 20 retained attachments were verified
on the collecting computer. Check the direct issuer and the
heading of Item 2.02 first. Retain the original label, date gap
and chosen attachment. Require a single current results sentence,
a quarter and an explicit complete end date. Only then open the
submission calendar, with the same issuer, duration and end.

| Event and primary 8-K | Fiscal end | Decision in 2024, UTC | Original 10-Q acceptance in 2024, UTC |
| --- | --- | --- | --- |
| [50 Devon Energy](https://www.sec.gov/Archives/edgar/data/1090012/000119312524127511/d804489d8k.htm) | March 31 | May 2 13:00 | [May 2 16:00:34](https://www.sec.gov/Archives/edgar/data/1090012/000095017024051757/dvn-20240331.htm) |
| [70 Principal Financial](https://www.sec.gov/Archives/edgar/data/1126328/000110465924052069/tm2412710d1_8k.htm) | March 31 | April 26 13:00 | [May 1 18:57:22](https://www.sec.gov/Archives/edgar/data/1126328/000141057824000583/pfg-20240331x10q.htm) |
| [92 Discover](https://www.sec.gov/Archives/edgar/data/1393612/000139361224000028/dfs-20240417.htm) | March 31 | April 18 13:00 | [May 1 20:27:51](https://www.sec.gov/Archives/edgar/data/1393612/000139361224000032/dfs-20240331.htm) |
| [174 Trimble](https://www.sec.gov/Archives/edgar/data/864749/000086474924000251/trmb-20241106.htm) | September 27 | November 6 14:00 | No matching submission through December 31 |

The three originals came after the cutoff even without the
30-minute processing allowance. Discover is already a
[separately recovered comparison](us-spacing-exceptions-results-20261227.md).
Its prior quarter cleared the earlier-only metadata test. Its
[December 23 amendment](https://www.sec.gov/Archives/edgar/data/1393612/000139361224000074/dfs-20240331.htm)
cannot replace the original. The end of the archive limits the
Trimble search.

[23 Stanley Black & Decker](https://www.sec.gov/Archives/edgar/data/93556/000009355624000006/swk-20240201.htm)
and [171 Citizens Financial](https://www.sec.gov/Archives/edgar/data/759944/000075994424000170/cfg-20241016.htm)
identify their results by quarter. A balance sheet, liquidity
or capital date cannot supply the missing duration and end.
The other eleven consist of four preliminary announcements,
three presentations, two absent exhibits, one operations update
and one subsidiary report. Leave all 13 unassigned.

## Fourteen end dates with two durations

Each of these events has independent quarterly and annual
evidence. The 14 current and 14 previous ends were compared
to both forms. All 28 have one 10-K and zero matching 10-Qs
in the retained interval. There are no amendments to those
exact periods and forms in that archive. All 14 older annual
reports pass the earlier-only screen. Among current annual
reports, eleven filed on later days, one missed the clock and
two met the necessary timing conditions. Those two are already
in the original 40. Neither can be used as a fourth-quarter
filing. No inferred fourth quarter, recomputed EPS or replacement
for a quarterly comparator enters the study.

## Reproduction

Use the quantitative computer and the deepstock Conda environment.
The first module verifies the original dates without consulting
the periodic calendar. The second requires its exact saved digest,
the [amendment calendar](us-amendment-calendar-results-20261227.md)
and the original submissions. Both accept `--save` for the
separate private registers. No download, price, trial, change to
the sample, historical receipt assumption or holdout access.

| Module | SHA-256 |
| --- | --- |
| `scripts.report_sec_missing_dates` | `2bd5d5c65bab85c5e304c68b253888142de9f4121e98373d7053dbf01f89f6fa` |
| `scripts.report_sec_missing_matches` | `40f11c02b48b712980ac07f4db0e0f9ec0790d1ed055cdb027cafd9628e288d8` |
