# Check auction and turnover arithmetic at the 14:57 boundary

December 28, 2026 in China. [Retrospective source selection](cn-monthly-closing-minutes-plan-20261228.md).
The [Shanghai schedule](https://www.sse.com.cn/aboutus/mediacenter/hotandd/c/c_20180806_4607055.shtml)
has a 14:57 to 15:00 closing call period. A minute label
at 14:57 can include the last continuous-trading minute.
Reopen all 46 observations and preserve controls, the
two March discrepancies, original rounding, auction and
earlier time-window tests.

1. Match literal daily totals separately with both
   original daily sources. Compare the 48 BaoStock bars
   to five-minute sums ending at identical printed times,
   counting 09:30 with the first block only. Retain
   09:30 alone and count disagreements by block. Keep
   14:55 and 15:00 distinct. Compare 14:56 through
   15:00 individually by activity. No price inspection.
2. Compare the final 15:00 quantity, all labels after
   14:57 and all labels from 14:57 inclusive against the
   [auction observation](https://tushare.pro/document/2?doc_id=354).
   Retain whether 14:58 and 14:59 include positive
   activity, and whether 14:57 or both previous labels
   are required to reach the final five-minute sum.
3. Compare cumulative volume through 14:55, 14:56, 14:57,
   14:58, 14:59 and 15:00 against each original daily
   total and its exact remainder after the auction.
   Only an exact match to one of these known amounts
   may carry its established rate comparison. Never
   infer quantities by solving for the required turnover,
   scaling to fit, or filling an absent minute. Report
   unresolved remainders and residuals separately.
   Preserve cases, controls and supplied historical date.
4. Map to the existing 18 distinct single-window closing
   issues and 43 uses where available. Keep duplicate
   monthly uses separate. Check controls and inconsistent
   sources with the same criteria. No new eligibility,
   adjustment, portfolio or holdout. Use Conda deepstock.
