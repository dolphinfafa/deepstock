# Two C1 rate discrepancies and their dividend bases

December 28, 2026 in China. The [two outstanding rate checks](cn-monthly-field-uses-results-20261228.md)
affect 12 monthly uses for 002357 and two for 601126. In
the first case the existing reported turnover agrees with
an earlier public reference. In the second the alternate
turnover agrees with the earlier **total** at four-decimal
tolerance, but fails at six decimals. Deducting treasury
shares for the dividend does not reconcile either rate.
Keep both original questions open.

## Evidence independent of trading activity

Use the [fixed allocation scope](cn-paired-distribution-plan-20261228.md)
and both [native readings](cn-paired-share-readings-results-20261228.md).
Keep all 35 selected file entries for these four issuers.
Reopen six documents and seven specific pages. Both readers
must agree on the normalized text. Preserve the original
publisher and ownership dates and all other actions.

- [002357 on April 20](https://static.cninfo.com.cn/finalpage/2013-04-20/62391405.PDF#page=1)
  and [002358 on June 18](https://static.cninfo.com.cn/finalpage/2013-06-18/62589871.PDF#page=1)
  use the then-current total as the base. The [June registration](https://static.cninfo.com.cn/finalpage/2013-06-27/62616045.PDF#page=1)
  mentions an investment, a subsidiary and business registration.
  Exclude that registered capital. A stock code on the cover
  cannot identify the subject of every amount.
- The [601126 allocation](https://static.cninfo.com.cn/finalpage/2020-07-02/1207992307.PDF#page=1)
  explicitly subtracts the excluded repurchased shares
  from the end-2019 total. The result exactly equals the
  stated distribution base. This plan has neither stock
  dividends nor capital conversion. The [August H1 report](https://static.cninfo.com.cn/finalpage/2020-08-28/1208274591.PDF#page=30)
  shows exactly the same repurchased amount in the dedicated
  account and its domestic ordinary line. The [capital history](https://static.cninfo.com.cn/finalpage/2020-08-28/1208274591.PDF#page=51)
  states unit face value for an earlier issue and registered
  currency capital in ten thousands with two decimal places.
  Converting that capital at face one gives the same numeric
  total as the prior count. Keep the scale and date caveat.
- [601127 on July 16](https://static.cninfo.com.cn/finalpage/2020-07-16/1208036495.PDF#page=1)
  states a numerical **pre-plan total**. Use that figure
  at its own reference point. Do not carry the record-day
  formula from other announcements forward. Preserve the
  earlier [conversion filing](https://static.cninfo.com.cn/finalpage/2020-07-02/1207991735.PDF)
  and [October conversion filing](https://static.cninfo.com.cn/finalpage/2020-10-13/1208538971.PDF)
  for separate column and date checks.

## Test the exact stored quantities

All four daily volumes match across both original sources.
A check at four or six decimals measures percent turnover
with an inclusive half-unit tolerance at that precision.
Keep the second source's actual six-decimal center even
when testing the wider four-decimal tolerance.

| Security and historical day | Earlier public quantity | Exact stored share match | First, 4 | Second, 4 | Second, 6 |
| --- | --- | --- | --- | --- | --- |
| 002357, July 15, 2013 | April issued base | Total and unrestricted | Fits | Fails | Fails |
| 002358 peer, same day | June issued base | Total only | Fails | Fails | Fails |
| 601126, October 23, 2020 | Prior year-end total | Total only | Fails | Fits | Fails |
| 601126, same day | Excluded shares | None | Outside | Outside | Outside |
| 601126, same day | Dividend base | None | Outside | Outside | Outside |
| 601126, same day | H1 buyback account | None | Outside | Outside | Outside |
| 601127 peer, same day | Pre-plan total | None | Outside | Outside | Outside |

Fits and fails are exact integer comparisons with a
matching held amount. Outside means that even the entire
100,000-share bucket containing the printed reference is
disjoint from the compatible interval. A boundary bucket
without an exact agreement is inconclusive. At most 128
touched buckets per check. None was unbounded, empty or
over budget here. No reference matches the separate free
share field. The two appearances of the repurchased
balance are retained independently by document.

A registered total, a dividend distribution base and
unrestricted circulation have different meanings. Earlier
counts do not establish the daily quantity or the provider's
calculation. The [indicator close difference](cn-indicator-identity-results-20261227.md)
on 002357 remains. Both original volumes match on this
small check. No conclusion about market-wide volume or
execution follows. No rate change or backdating.

## Offline verification

In Conda deepstock, run the [local evidence reader](../../scripts/cn_paired_distributions.py)
on the quantitative computer. Verify its digest-only
references on the development server before running the
[comparison](../../scripts/report_cn_paired_distributions.py).
Neither statement text nor original data values travel
between the hosts. The comparison includes the original
367 control pairs and all 28 rate disagreements for source
verification. No provider request or alternative selection.

```bash
python -B -m scripts.cn_paired_distributions --save
python -B -m scripts.report_cn_paired_distributions --save
```

Public comparisons SHA-256
`dad5312637e5172ed67bf047daa49c383ca11201811388e123bb3469a1d8bfc9`.
Private checks SHA-256
`a23bcf7023135c9eebadcadef77c364421b4c25bdf687ce8d08bcdf445f4bead`.
No change to the investment calendar, signal cutoff, cost
assumptions, original admission failures or sealed period.
