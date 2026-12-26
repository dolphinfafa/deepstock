# SEC original cutoff margins

December 27, 2026 in China. In the [200-event register](us-release-window-results-20261227.md),
ten original 8-K bounds leave 30 minutes or less before the
decision. The shortest leaves **14 seconds**. Of the 38 with
both a potentially timely periodic filing and a timed distribution,
the periodic report supplies the latest bound in 27. Keep the three
clocks separate. A few seconds remaining cannot establish retrieval
or extraction by that deadline.

## Calculation

Use the [fixed comparison](us-cutoff-plan-20261227.md) and all
[original matches](us-periodic-matches-20261225.csv). For each
decision use 09:00 US Eastern on the original XNYS session. The
8-K time is the later of the archive's SEC public time and original
acceptance plus the fixed 30 minutes. The public-time condition
binds in five cases. A filing or release at the cutoff fails.
Keep daylight saving time and holidays. Do not change the approved
A4 allowance or substitute publication for receipt.

The periodic lower bound requires a filing day on or before
the decision date and acceptance plus 30 minutes strictly before
the cutoff. Keep the day restriction separate. A day alone has
no minute. In particular, 23 of 40 possible reports have a filing
date on the decision day even when their accepted time is earlier.
An unobserved publication time can shorten the measured interval
or rule the document out entirely.

The public minute plus 30 minutes lies in an interval including
its start and excluding the next minute. Subtracting from the
cutoff gives a lower bound excluded and upper bound included.
For each joint case subtract the latest of the three bounds.
When an exact instant controls the entire minute, both ends
are identical. No evaluated interval straddles the 30-minute
comparison. Counts use the upper end.

| Clock | Cases | Smallest remaining time | Central observations in seconds | At most 30 minutes |
| --- | ---: | --- | --- | ---: |
| Original 8-K | 200 | 14 s | 8,919 and 8,935 | 10 |
| Published minute at original cutoff | 190 | Over 29 through 30 min | Both over 8,940 through 9,000 | 3 |
| Possible periodic reports | 40 | 23 min 36 s | 51,146 and 52,177 | 1 |
| All three clocks | 38 | 14 min 53 s | 39,904 and 42,268 | 2 |
| All three with the earlier four two-year EPS comparisons | 4 | 1 h 10 min 49 s | 8,904 and 39,904 | 0 |

The middle two observations are displayed separately. For an
interval, the two ordered lower endpoints and two ordered upper
endpoints bound those positions. The displayed times are possible
upper limits on usable processing time. There is no assumption of
a vendor delay beyond the fixed comparison. The [live receipt
audit](us-live-receipts-20261226.md) records actual observations
for a different period.

## Where the time is lost

- [Entergy, index 22](https://www.prnewswire.com/news-releases/entergy-reports-2023-financial-results-initiates-2024-guidance-302068479.html) was
  accepted at 08:29:46 ET on February 22, 2024. The 8-K bound
  is 08:59:46. Its [10-K](https://www.sec.gov/Archives/edgar/data/65984/000006598424000012/etr-20231231.htm)
  was filed the next day. The 06:30 release does not change
  that missing periodic evidence.
- [Hershey, index 78](https://www.prnewswire.com/news-releases/hershey-reports-first-quarter-2024-financial-results-reaffirms-2024-net-sales-and-earnings-outlook-302135302.html) has
  a [10-Q](https://www.sec.gov/Archives/edgar/data/47111/000004711124000023/hsy-20240331.htm)
  acceptance at 08:06:24 ET on May 3. The periodic clock leaves
  1,416 seconds.
- [Southern Company, index 192](https://www.prnewswire.com/news-releases/southern-company-reports-third-quarter-2024-earnings-302292488.html)
  has an 8-K acceptance at 08:15:07 ET on October 31. This
  leaves 893 seconds. The [10-Q](https://www.sec.gov/Archives/edgar/data/92122/000009212224000089/so-20240930.htm)
  has the same filing date as the decision. Its earlier
  acceptance cannot verify delivery.

Of 183 periodic reports, 89 have a later filing date and another
54 fail the clock. Of the other 40, 17 were filed on a preceding
date. PepsiCo and Booking have no verified distribution minute
and stay outside the 38. The latest bound is periodic for 27,
the 8-K for five and distribution for five. One falls inside the
distribution minute, so the order is unresolved.

The [four previously checked cases](us-publisher-times-20261227.md)
all depend on the periodic clock and all have a filing date on the
decision day. Their respective intervals are 4,249 seconds for
Verisk, 52,177 for Arista, 39,904 for CrowdStrike and 8,904 for Apple.
The long spans after off-hours acceptance are especially sensitive
to missing first-delivery evidence. No earlier observation is imputed.

### Four different distribution dates for decisions

The earlier [release comparison](us-release-window-results-20261227.md#which-sessions-differ)
uses the publisher clock alone to identify a different theoretical
session in four cases. The following are ceilings in seconds,
each with a full minute of uncertainty. The preceding minute's
lower endpoint is excluded.

| Event | At the original 8-K cutoff | At the earlier publisher cutoff |
| --- | ---: | ---: |
| Steel Dynamics | 144,000 | 57,600 |
| FIS investor day | 89,100 | 2,700 |
| Lowe's | 95,400 | 9,000 |
| Pool | 91,800 | 5,400 |

These four still have late or absent periodic evidence. Keep the
existing 8-K sessions. A prospectively recorded source would need
an actual first receipt and successfully read original material.
The comparison adds no event, performance trial or holdout use.

## Replay

In the deepstock Conda environment run
`python -B -m scripts.report_sec_cutoff_margins` for the public
comparison. On the quantitative host add `--archived --save` to
verify the retained 200-event register before writing a separate
receipt. The public and archive paths require the same proof
`5ded15cebece90d0919b23758e1330e5c787d35483f6067e4c3fcf9dec953adf`.

The [subsequent filing-day check](us-filing-day-results-20261227.md)
tightens seven possible periodic intervals. Use its shorter joint
bounds for Intel, Arista, Axon and CrowdStrike. The longer intervals
above record the initial acceptance-only calculation.
