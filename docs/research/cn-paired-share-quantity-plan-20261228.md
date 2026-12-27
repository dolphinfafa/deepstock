# Cross the two turnover measurements with known quantities

December 28, 2026 in China. Follow the
[earlier intraday arithmetic](cn-turnover-intraday-results-20261227.md)
and [fixed share calendars](cn-paired-share-calendar-results-20261228.md).
The original tests already reveal which Tushare cases
fit the subtraction and which whole-day checks fail.
Treat the new comparisons as diagnostics only.

- Retain all 23 pairs with 2020 auction observations and
  the July 15, 2013 pair, which has no such evidence here.
  Use the two observed daily volumes and, only in 2020,
  each less the recorded 15:00 share quantity. Require
  original agreement with the prior auction checks.
- For each quantity use the Tushare basic rate at four
  decimals and the BaoStock rate at six, also retaining
  four-place tolerance around its actual six-place center.
  Compare each with the recorded circulating and issued
  quantities. Check the separate Tushare free-share rate
  on its own basis. Preserve exact rounding boundaries,
  missing coverage and cases where issued equals circulating.
- Check the 601126 annual and June repurchase quantities
  only through equality with those recorded bases. Keep
  the second October residual and all peers visible.
  No reverse engineering an alternative quantity,
  new input, access, subscription, corrected rate,
  outcome, performance or order. Offline in Conda deepstock.
