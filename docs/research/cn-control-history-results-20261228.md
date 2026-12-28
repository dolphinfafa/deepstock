# Follow the original share changes through complete years

December 28, 2026 in China. The [preselected histories](cn-control-history-plan-20261228.md)
contain 1,454 exchange dates across four stocks.
All 354 comparable observations retained on those
stocks have a unique original date and both source
receipts. On 36 of these observations the second
rate fits a later recorded circulating balance.
The result warrants a timing check. It does not
establish that the vendor knew it on the earlier day.

## First inventory

Use 2013 for 002357 and 002358, 2014 and 2015 for
002563 and 002564. Use a change in the observed
quantity, retaining the dates on either side of gaps.
A missing observation cannot become a balance. The
transition count includes changes limited to the
restricted and total amounts.

| Code | Dates | Positive | Confirmed zeros | Changes | Earlier paired observations |
| --- | ---: | ---: | ---: | ---: | ---: |
| 002357 | 238 | 238 | 0 | 3 | 1 |
| 002358 | 238 | 224 | 14 | 2 | 1 |
| 002563 | 489 | 487 | 2 | 5 | 219 |
| 002564 | 489 | 402 | 87 | 6 | 133 |

- The original suspended or nonpositive days stay in the
  calendar. For 002564 they include 69 exchange days from
  May 26 through August 29, 2014 and five between April
  15 and 23, 2015. No interpolation in either interval.
- For 002357 both market-value flags and the withholding
  flag are on the earlier disputed observation. The first
  turnover rate fits the then-current circulating and total
  shares. The second six-place rate fits the next distinct
  circulating amount on August 22, 28 exchange sessions
  after July 15. Keep the
  [dated price check](cn-paired-share-prices-results-20261228.md)
  independent. The 002358 paired rate fits the current amount.
- On 002563 all 219 previously selected rates from each
  source agree with the nearest earlier circulating balance.
  None fit the current circulating amount. The separately
  recorded free quantity also yields 127 agreements in
  each series. These tests can overlap. Preserve the
  [restriction evidence](cn-turnover-notices-results-20261227.md).
- On 002564 all 133 paired primary rates fit the same-day
  circulating amount. Of the second-source rates, 80 fit
  it and 35 match the next distinct balance. Eighteen
  remain outside all tested widths on the adjacent class
  amounts. Class changes in 2014 occur March 7, March 11,
  May 15, May 23 and September 12. The only change in
  2015 occurs on April 23, after the five-day interruption.

## Recheck

Apply the [fixed neighboring tests](cn-control-neighboring-amounts-plan-20261228.md).
Count one primary half-increment, and retain the second
six-place and broader four-place tests separately.
Here each comparison uses half of one last displayed
unit at the applicable width. Keep the first and last
observation on every side and class changes across gaps.
Use the original development archive on the server in
Conda deepstock with
[the calendar reader](../../scripts/report_cn_control_histories.py).

```bash
python -B -m scripts.report_cn_control_histories --save
```

- Original dates SHA-256 `a94d97c2ee7a345951c2f11232888105517fe9e35e6129d15a58d437f489dea7`.
- Comparison SHA-256 `9ddd2c8097f86a68833038e3d4078d958518f52239fd4b09841c07e147e1d969`.

Continue with [the remaining public days](cn-control-secondary-results-20261228.md)
and [the issuer evidence](cn-control-disclosures-results-20261228.md).
No input substitution or change to either admission decision.
