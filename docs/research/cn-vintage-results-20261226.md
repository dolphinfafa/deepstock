# C1 development earnings and their actual disclosure dates

December 26, 2026. The [new source plan](cn-vintage-plan-20261226.md)
and [whole-universe follow-up](cn-universe-followup-20261226.md) used
the existing [Tushare income access](https://tushare.pro/document/2?doc_id=33)
and verified public disclosures. This is an independent diagnostic of
the development archive. It makes **no change** to the
[failed input admission](cn-monthly-coverage-20261225.md), registered
input rule, portfolio, simulation, trial ledger or sealed interval.

## What can actually be calculated

The same 108 monthly cutoffs cover 266,050 listed issuer-months,
253,720 after 365 days of listing. Use the most recent fiscal period
with an actual date strictly before each cutoff. For an interim
period, all three signed amounts must be visible. Compute current YTD
plus previous annual less prior-year same-period YTD in integer fen.
No stale-period fallback, forecast, nominal date or update flag.
These are mechanical counts, before document support and other input
checks. Two implementations agreed. One follows the original timeline,
the other builds dated versions and a complete component set in SQLite.

| Original consolidated history | Same complete terms | Added only missing terms | Newer and complete | Still or newly incomplete | No visible report |
| --- | ---: | ---: | ---: | ---: | ---: |
| 247,445 available | 245,309 | 0 | 2,099 | 37 | 0 |
| 6,204 incomplete | 0 | 5,721 | 351 | 132 | 0 |
| 71 without publication | 0 | 0 | 0 | 0 | 71 |

With the additional pre-adjustment records, 253,480 calculations have
all arithmetic terms, 169 still lack one and 71 lack a visible filing.
The net increase in **calculable** observations is 6,035. Of the 37
new omissions, 25 were outside the initial 432-issuer set. Restricting
the second pass to earlier failures would have missed them.

### All 169 incomplete observations

| What the documents show | Prior gap | Newly incomplete | Total |
| --- | ---: | ---: | ---: |
| 2019 annual first reported on the cutoff | 17 | 10 | 27 |
| 2019 annual first reported later | 89 | 27 | 116 |
| Earlier full annual report available | 23 | 0 | 23 |
| An earlier comparative published in 2011 | 3 | 0 | 3 |

- Withhold all 143 late annual uses, including the same-day group.
  A preview cannot substitute for the annual. Outside the initial
  directory, nine annuals have [delay checks](cn-interim-comparisons-20261226.md)
  and 16 more have verified full-report and summary dates. The latter
  25 issuer-months split into eight on the day and 17 later. The
  independent date and issuer queries covered 24 pages and 35 annual
  reports or summaries. Preserve three cancelled and three updated titles.
- The prior annuals under 000022.SZ (2017) and 002052.SZ (2011) were
  read in two places each. Six of the 23 arithmetic candidates have
  another comparative warning. The three observations for 601558.SH
  rely on the [October 2011 comparative](cn-historical-disclosures-20261226.md).
  These 26 must pass a review of the remaining components.
- The separate 71 observations without a provider report have
  [former-listing documents](cn-historical-disclosures-20261226.md).
  Keep the original identities. Explicit provider queries under the
  continuous old codes 000022.SZ and 000043.SZ returned zero rows for
  each of types 1, 4 and 5. The two continuous changes cannot justify
  bridging any separate listing.

## Why the gain in arithmetic coverage is insufficient

All 3,086 listings have receipts for types 5 and 4. The 6,172 hashed
response versions include the ten initial requests. Type 5 returned
1,938 rows and 1,922 distinct dated amounts, with 16 repeats and 2,245
empty histories. Type 4 returned 208,312 rows. Exclude 235 after the
window. Of 106,626 distinct in-window dated keys, 68 have competing
values. Preserve exact decimal precision. Of the 739 first-copy checks,
type 5 matched the original date and amount on 669. Sixty-six lacked a
matching period, two had incomplete precision, one differed in date and
one differed in amount. For example, the [000030 revision](cn-historical-disclosures-20261226.md)
pairs a later loss with the date of an earlier profit.

Within the original 6,204 missing calculations, 6,228 required terms
were missing. The following screens progressively narrow the evidence.
The independent SQL register agrees with the chronological reader.

| Test applied to all missing parts for a month | Remaining |
| --- | ---: |
| Candidate dates precede the cutoff | 6,056 |
| Agreement with the earliest located copy on date and amount | 6,028 |
| Same agreement with the most recent copy before cutoff | 4,955 |
| No warning on those latest titles | 4,370 |
| Same period and prior terms retained, no later comparison alert | 3,694 |

The final step removes 256 cases with a changed calculation and
[420 with later comparison alerts](cn-interim-comparisons-20261226.md).
Each of the remaining 3,694 still has two other components to check.
Keep a separate 826 with later same-amount copies. Two of these
have a different amount on another component. The
[component check](cn-component-plan-20261226.md) requires the whole
calculation on its own dates, including all applicable earlier revisions.

## Comparisons with a later statement

A type 4 comparison never supplies an original amount or date here.
Re-read the literal amounts from all three receipt sets before computing
differences. Of the original 283 discrepancies with public comparisons,
263 prior amounts match type 5 on both date and amount. Seven later
amounts match type 4 on the type 1 release date. Six meet both tests.

Across complete arithmetic observations the **18,925** different and
**143** ambiguous references are uses of a prior interim period.
They affect 1,302 issuers. No monthly observation has both outcomes.
The 509 additions with differences include the focused 420. Do not sum
the two. These are review flags. A legitimate restatement, an issuer
change and a provider error have different implications.

| Diagnostic | Previously complete months | Previously missing months | Distinct source pairs |
| --- | ---: | ---: | ---: |
| Ambiguous | 143 | 0 | 41 |
| Two different amounts | 18,416 | 509 | 5,240 |
| Exactly one fen | 334 | 13 | 92 |
| More than one fen through CNY 100 | 401 | 7 | 116 |
| Above CNY 100 | 17,681 | 489 | 5,032 |
| Opposite signs | 1,435 | 58 | 409 |
| One amount zero | 8 | 0 | 2 |
| More than 10% of the absolute nonzero prior | 8,354 | 261 | 2,373 |
| Nonzero prior denominator | 18,408 | 509 | 5,238 |

Deduplicate by issuer, period, original date and value, comparative date
and value state. The magnitude rows partition non-ties. Sign and percentage
rows overlap them. For the 18,925 differences, 18,849 comparative dates
equal the publication of the selected current report, 46 precede it and
30 follow it. Thirteen share the prior date. For the 143 ambiguities,
141 share the current date and two precede it.

For 600848.SH the [2017 Q1 report, page 3](https://static.cninfo.com.cn/finalpage/2017-04-28/1203415949.PDF#page=3)
prints CNY 55,990,095.52 current, 3,080,906.20 adjusted and 3,302,459.91
before adjustment. The type 1 releases agree with the current and
earlier native amounts on their own dates. One of two type 4 values
agrees with the adjustment. The other has a third decimal place.
Preserve the unresolved conflict. Never round the latter into a match.

## Reproduction on the server

Use the existing deepstock Conda environment, Poppler and private
evidence folders. Offline commands have no network dependency. Saving
registers writes only hashed evidence alongside the supplements.

```bash
python -B -m scripts.capture_cn_statement_versions --scope development --offline
python -B -m scripts.report_cn_vintage_bridge --scope development
python -B -m scripts.audit_cn_statement_timeline --scope development --save-register
python -B -m scripts.report_cn_release_dates
python -B -m scripts.report_cn_residual_disclosures --scope priority --save-register
python -B -m scripts.report_cn_residual_disclosures --scope development --save-register
python -B -m scripts.report_cn_comparative_alerts --save-register
```

| Local evidence | SHA-256 |
| --- | --- |
| Additional provider responses | `02336ac114c8a9623e9d346ac80ee8ac8d56a0dee92bcfd8b0d2c65aebd6e5fc` |
| Full SQL replay | `a3443d814e192777a98d1a2d3ab5291f0da5ce6d32ddaae36d9e3a63b35b15e8` |
| First 6,216 signed checks | `7ede2f9b2dd711096c788d7b8ae635b9a55f10199d8054f6b9b359f7aec2a951` |
| All 6,241 signed checks | `3bc7ece3b5355779e07d1a9155270b240f1ae159e39e9e22c79a379d03461d1d` |
| Comparative evidence | `901b6ccfdf9db6edc690638e9390fccaa37b4d1d17cacc0e543bf17e3ae8198c` |
