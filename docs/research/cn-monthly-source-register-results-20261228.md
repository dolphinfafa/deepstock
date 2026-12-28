# The 625 monthly C1 questions on the full dated calendar

December 28, 2026 in China. **197 of 625 issuer-months** need
market evidence. Another 383 have listing or announcement
timing constraints. The other 45 have documentary comparisons.
The [original thresholds](cn-monthly-c1-preregistration-20261224.md)
and [both failed admissions](cn-monthly-coverage-20261225.md)
stand. Waiting for a missing fiscal term differs from finding
a price or share record that conflicts with another provider.

## Distinct questions and common history

The [reconciliation](cn-monthly-source-register-plan-20261228.md)
replays 253,720 mature combinations and 108 cutoffs, including
231,696 with an ordinary treatment and a quote. Preserve the
[original 581](cn-monthly-field-uses-results-20261228.md).
The [additional controls](cn-control-window-results-20261228.md)
refer to 79 such months. They overlap 35 earlier ones and add
19 paired and 25 additional months. The union contains 381
issuers across 103 cutoffs.

| Original scope | Months | Distinct issuers | Distinct cutoffs | Months with one disputed market day |
| --- | ---: | ---: | ---: | ---: |
| Short listing history or annual publication timing | 383 | 347 | 75 | 0 |
| Other documented fiscal calculations | 45 | 5 | 26 | 0 |
| Daily fields or identity | 197 | 32 | 69 | 119 |
| Union | 625 | 381 | 103 | 119 |

The 383 consist of 288 histories shorter than 250 sessions
and 95 cases where a necessary annual filing came on the
cutoff date (13) or later (82). Never backfill trading before
listing or a subsequent fiscal release. Of the 45 documentary
questions, 14 have additional cautions. Their 22 absent and
23 incomplete provider calculations remain recorded.

The 197 include 119 with one disputed issuer-day and 78 with
several. In the first group, 92 have a single original rate
dispute, 12 a historical symbol question, three a displayed
zero and 12 an additional rate comparison. Recheck source
dates before counting a single daily question as repeated
evidence. Across all 197 there are 661 distinct issuer-days.
The original 305 and the additional 357 overlap once on
002357.SZ, July 15, 2013, with 12 common uses. The long
history has 7,063 links (3,029 plus 4,046 less 12). The short
history has 653 uses across 64 distinct months. The [34 at
cutoff](cn-monthly-cutoff-classes-results-20261228.md) are in
both. For 002564 the 44 unresolved March to May dates account
for 364 uses in ten long windows, 35 uses in two short ones
and two directly at cutoff.

## Other evidence on the same dates

The [original 39,003 marked keys](cn-joint-coverage-results-20261227.md)
and full calendar agree. A calendar issue below is a disputed
trading condition, unknown treatment, a missing quote matched
to a listing suspension, inconsistent shares or a band conflict.
The next five sessions are retrospective evidence. A confirmed
halt and a delay have their own rows. Keep every withheld open.

| Attribute | All mature | Outside quoted normal | In 625 | Other quoted normal |
| --- | ---: | ---: | ---: | ---: |
| Months | 253,720 | 22,024 | 625 | 231,071 |
| Missing or incomplete fiscal calculation | 240 | 100 | 140 | 0 |
| Possible fiscal addition | 3,694 | 602 | 1 | 3,091 |
| Different or ambiguous later comparison | 19,068 | 1,542 | 60 | 17,466 |
| Of which ambiguous | 143 | 4 | 0 | 139 |
| Calendar issue at cutoff | 757 | 738 | 1 | 18 |
| Calendar issue in next five | 973 | 901 | 2 | 70 |
| Explicit delay in either | 88 | 22 | 0 | 66 |
| Confirmed halt in either | 16,729 | 13,571 | 6 | 3,152 |
| Listing ended during next five | 8 | 3 | 2 | 3 |

The single current issue in the 625 concerns the September
exercise and also occurs in the following record. The other
following issue is a trading dispute. The six halts are later
observations. The sole possible fiscal addition has a short
listing history. The 60 comparisons split into 22 short
histories and 38 market questions. Outside this register the
remaining 18 current issues are 16 disputed trading records
and two band conflicts. Among 70 later issues 60 concern
trading and ten concern treatment. None of the 231,071 is
certified by exclusion. [Historical delivery](cn-monthly-clock-results-20261228.md)
remains unknown.

## Replay

In Conda deepstock on the existing server use the [offline
reader](../../scripts/report_cn_monthly_source_register.py).
The scoped trace opens the verified result and distinguishes
observation dates from the complete retrospective review.
It cannot supply a signal, return, eligibility or price.

```bash
python -B -m scripts.report_cn_monthly_source_register --save
python -B -m scripts.report_cn_monthly_source_register --symbol 002564.SZ --cutoff 20140331
```

SHA-256 `1f9c3ceba730cb4f8a471624d1bfaa4a982a9d687468f921d48abbca38f1ccc8`.
