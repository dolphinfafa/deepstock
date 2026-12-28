# Disputed dates against release disclosures and the original C1 grid

December 28, 2026 in China. [Release checks](cn-control-release-bases-plan-20261228.md)
extend the [adjacent document checks](cn-control-next-balances-results-20261228.md)
and [initial 002564 comparison](cn-control-availability-results-20261228.md).
All dates use the same original two series. The comparisons
below are diagnostic. No amount was inferred by solving for
the rate denominator.

## Results against the fixed candidate amounts

| Code | Positive | Tushare fits | BaoStock fits | Disputed | Earlier match | Same day | Later only | Unresolved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 002357 | 238 | 215 | 238 | 152 | 72 | 0 | 80 | 0 |
| 002358 | 224 | 224 | 224 | 0 | 0 | 0 | 0 | 0 |
| 002563 | 487 | 422 | 422 | 52 | 28 | 0 | 24 | 0 |
| 002564 | 402 | 402 | 358 | 153 | 0 | 0 | 109 | 44 |
| Total | 1,351 | 1,263 | 1,242 | 357 | 100 | 0 | 213 | 44 |

The last four columns cover the second rate on disputed
days only. For multiple fits count the earliest available
date **among the tested documents**. For a sum require both
inputs. This clock cannot date vendor knowledge or establish
that the first public evidence came from this selection.
Changing the second tolerance from six to four places has
the same group counts. Preserve five primary boundary
observations on 002563. All 103 nonpositive or missing
exchange dates are separate, with unchanged statuses.

- For 002357 the March 9, 2013 annual report closing
  agrees in all three classes with the two subsequent
  fiscal openings. The first 26 second rates fit that
  opening. Adding the February notice release to it fits
  87 more from February 18 to June 28, including 15
  before the March 9 report and 72 from March 11.
  The July 1 to August 21 span of 38 matches the later
  June closing. December 31 matches the subsequent
  annual closing. The primary has no tested match on
  its first 23 dates. A share quantity based on the
  earlier capitalization still has a conditional status.
- For 002358 the same calculation reproduces the notice
  closing and the three June classes. Unrestricted shares
  stay level after the September issue, through year-end.
- For 002563 the [April 16 registration](cn-turnover-notices-results-20261227.md)
  gives two distinct balances. From March 12 through
  April 15, 2014, 24 second rates fit the post-registration
  amount. From March 12 through April 22, 2015, 28 fit
  the pre-registration amount. Both primary runs fit
  issued shares. This step dates the tested amounts to
  that April document. Other earlier sources and the
  originally observed series need separate consideration.
  On the 219 intervening positive dates both rates fit
  the registered amount and the primary daily circulating
  class fails. Preserve the original share and market
  value fields. Both sources lack a tested amount on
  65 positive dates from September 25, 2015 onward.
- For 002564 the last-day match raises later-only
  cases to 109. The 44 second rates from March 11 to
  May 14, 2014 remain unresolved. Keep the distinction
  between nominal and actually tradable release amounts.

## Monthly overlap

Join the original [357 differences and 85 windows](cn-control-window-results-20261228.md)
without new observations or changes to the original
normal and quoted flags. Each column counts distinct
issuer-months with one or more affected observations.

| Fixed chronology of second match | 250 sessions | 20 sessions | At cutoff | Long uses | Short uses |
| --- | ---: | ---: | ---: | ---: | ---: |
| Later only | 67 | 17 | 12 | 2,446 | 215 |
| Earlier | 29 | 6 | 5 | 1,236 | 102 |
| No match | 10 | 2 | 2 | 364 | 35 |
| Distinct union | 79 | 23 | 19 | 4,046 | 352 |

The three rows can overlap within a month. Six more
windows lack the normal quoted status. For all 85,
73 have later-only long-window uses. The expanded
review list remains 625 of 231,696 normal quoted
issuer-months. No input repair or new admission follows.

## Receipts

Use `--save` on the quantitative computer and server,
respectively, in Conda deepstock.

- `scripts/cn_control_release_bases.py`
  `7005a20a8fa52c3823507a52a2ee030d4c38cbcbef7e4ae965d86af4e8e61874`
- `scripts/report_cn_control_release_bases.py`
  `e5889fc0a8a94bab59abf9230a0c8eaf74ce81c7c27ad570f6ebe2e4826f89aa`
