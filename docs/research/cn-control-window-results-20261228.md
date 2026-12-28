# C1 window counts after the extended cross-source check

December 28, 2026 in China. The [357 dated differences](cn-control-secondary-results-20261228.md)
touch 79 normally classified quoted issuer-months.
Of these, 35 already appear in the [original 581](cn-monthly-field-uses-results-20261228.md),
19 in the [additional control list](cn-monthly-control-dates-results-20261228.md)
and **25 are newly identified**. The broader list now
has **625 of 231,696** normally classified quoted months.
Keep the original 581 in the original report. This wider
list tracks questions for verification. It cannot be read
as a failure rate, a list of corrections, or an exclusion rule.

## Exact overlap

| Normal quoted | Long | Short | At cutoff | Long day uses | Short day uses | Original overlap | Earlier peer additions | New |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 002357 | 24 | 9 | 8 | 1,884 | 154 | 12 | 0 | 12 |
| 002563 | 25 | 4 | 2 | 634 | 50 | 23 | 0 | 2 |
| 002564 | 30 | 10 | 9 | 1,528 | 148 | 0 | 19 | 11 |
| Total | 79 | 23 | 19 | 4,046 | 352 | 35 | 19 | 25 |

- Count each security and cutoff once regardless of
  repeated day uses. The full grid of 253,720 across
  108 cutoffs gives 85 long, 24 short and 19 same-day
  months. It has 4,396 long and 360 short uses. All
  85 have positive history on the original cutoff issuer
  clock. Six unquoted months explain the gap to 79.
- Ages in exchange sessions include the cutoff and run
  through 249 or 19. Reproduce every one of the original
  23 peer windows including days and ages. The retained
  July 15 observation on 002357 was a case. It is not
  counted as a second peer. Each of the 357 dates has
  an original window. There are no new cutoffs or ranks.
- Of the 25 new months, ten include the dispute at the
  close itself, ten have a short-window use and all 25 a
  long-window use. The ten exact closes include six for
  002357 in January through June 2013, March 2014 for
  002563 and January through March 2014 for 002564.
- The 103 agreements with later classes in the daily
  comparison touch 29 normal quoted long windows,
  seven short and five cutoff dates. Other disclosures
  could affect the interpretation. They cannot change
  the observed difference count.
- Under this wider interpretation the separate market
  questions grow from 153 to 197, keeping 383 structural
  listing or timing cases and 45 separate financial ones.
  Preserve the 219 older-class agreements and all original
  source clocks. These selected stocks cannot establish
  the remaining market's quality.

## Reproduction

Use [the frozen grid comparison](../../scripts/report_cn_control_months.py)
after the daily check in Conda deepstock on the development
server. Both original admission failures remain. No new
purchase, correction, decision or sealed data.

```bash
python -B -m scripts.report_cn_control_months --save
```

Register SHA-256
`39393ffeb9a5b0a724626b7de888a60c60008fbee50c957f12b3c9f875923433`.
