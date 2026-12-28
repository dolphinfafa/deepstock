# What the 34 direct C1 cutoff questions mean

December 28, 2026 in China. All 34 have positive traded
volume and matching daily quantity and close between the
two sources. **On 19 the turnover rates disagree beyond
four-place tolerance. In 11 others both rates fit the
registration, but the circulating share and value fields
do not.** Keep all original observations and their different
evidence requirements.

## Hold each cutoff fixed

Follow the [cutoff plan](cn-monthly-cutoff-classes-plan-20261228.md)
on the [same review keys](cn-monthly-source-register-results-20261228.md).
Count the unadjusted daily price times the recorded issued
and circulating counts against both recorded market values.
Allow half a yuan on each. For rates retain the original
Tushare four-place and BaoStock six-place percentages. Test
the latter separately with four-place tolerance.

| Direct issue | Months | Both value products | Tushare on recorded circulation | BaoStock at four places | BaoStock at six places |
| --- | ---: | ---: | ---: | ---: | ---: |
| Different rates | 19 | 19 | 19 | 0 | 0 |
| Registered restriction | 11 | 11 | 0 | 0 | 0 |
| Printed zero | 2 | 2 | 2 | 2 | 2 |
| Tenfold scale | 1 | 0 | 0 | 0 | 0 |
| Share exercise | 1 | 1 | 1 | 1 | 0 |

### The 19 rate disagreements

Use only dated comparisons to the Tushare circulating
quantity. All 19 price and quantity products reconcile.
Eight of the 19 rates are also compatible with gross issued
shares. Exact equality with a published amount does not
extend its validity to later dates.

- Five have an earlier reported closing amount. For 002357
  the [August 2012 interim](cn-control-early-borders-results-20261228.md)
  supports January 2013 and the [August 2013 interim](https://static.cninfo.com.cn/finalpage/2013-08-22/62973393.PDF)
  supports December. For 002564 the [reported endpoints](cn-control-fixed-balances-results-20261228.md)
  support January and February 2014 and December 2015.
  The last has both the April and August 2015 references.
- Six on 002357 from February to July 2013 match the
  [conditional closing](cn-paired-share-releases-results-20261228.md)
  after the February 18 release, using the earlier capitalization.
- Two on 002563 use the March 2014 and March 2015 month-ends.
  Each matches gross shares after nominal release, without
  proving a complete change in actual circulation.
- Two on 002564 match the [nominal March release](cn-control-availability-results-20261228.md#contemporaneous-march-balance)
  through April 2014. Actual availability was lower. Four
  more from December 2014 through March 2015 match the
  [September scenario](cn-control-availability-results-20261228.md)
  calculated on the May and August 2014 bases. These four are
  at or beyond the earlier study's December 31 boundary.
  Keep this arithmetic historical.

The second feed has six matches to earlier amounts, eleven
to later amounts only and two open questions. The initial
split was five, twelve and two. The [earlier March notice](cn-control-pre-release-results-20261228.md)
changed the date of one comparison. It did not settle the
applicable share class.

### The other 15

- For 002563, April 2014 to February 2015, both original
  rates fit the 70 million registered balance on all eleven.
  The daily price times 670 million reproduces both stored
  values. The circulating value fails on the registered
  amount. Passing the market product alone is insufficient.
- For 000033 on May 31, 2017 and 600432 on May 31, 2018
  a four-place zero and a small positive six-place rate
  both match the recorded quantity and circulation. Retain
  the observed zeros. Both sessions had trades.
- For 002862 on July 31, 2020 the [May distribution](https://static.cninfo.com.cn/finalpage/2020-05-23/1207851921.PDF#page=2)
  predates the cutoff. The August release does not. Both
  products and the first rate fit one tenth of the stored
  share quantities. The second fits at four places only.
- For 603882 on September 30, 2020, the [September exercise](cn-share-exercise-20261226.md)
  raised the circulating field while the total kept the old
  amount. The rate fits the larger count. Both amounts agree
  with their own products despite circulating shares exceeding
  total shares. The later quarterly report remains separate.

Preserve the [precision limits](cn-paired-rate-scale-results-20261228.md)
on both 2020 comparisons. Use Conda deepstock on the existing
server after the pre-release review. Run
`python -B -m scripts.report_cn_monthly_cutoff_classes --save`.
SHA-256 `ad8165dc98532a96bca57da8747129bda8fdde01d85be95884be285b5b35ceb8`. No eligibility, order,
holdout, field replacement or economic conclusion.
