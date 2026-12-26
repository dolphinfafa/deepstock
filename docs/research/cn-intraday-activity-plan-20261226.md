# C1 activity evidence around disputed openings

December 26, 2026. The [independent daily flags](cn-status-source-plan-20261226.md)
cannot identify the first interval of trading. A same-day notice alone
also cannot establish participation in the opening auction. The
[BaoStock history service](https://www.baostock.com/mainContent?file=stockKData.md)
supports five-minute volume. Use strictly development observations and
no price, return or decision calculation.

## Freeze the requests before checking any bars

- Regenerate the 2,112 disputed openings, 878 previously timed delays
  and 395 quotes outside the supplied band. Keep overlapping indicators
  and count each issuer-day once. Preserve the 307 disputed monthly
  slots and the first session and month-end groups separately.
- For each target take the immediately preceding common session if the
  same historical code was listed and had a regular quote without a
  band exception. Keep unavailable controls unavailable. No search
  for a substitute after seeing activity. No controls for first listings.
  Include first listings themselves among the targets.
- Use contiguous runs of selected exchange sessions, only under the
  historical code. Never cross a change or delisting, and cap each
  request at ten sessions. Request unadjusted date, time, identifier
  and volume only. No index, private account, ranking or P&L fields.
  Preserve positive, zero, blank and missing intervals independently.
  Stop on service rejection or unverifiable identity.
- Use a dedicated private archive and the same checked SDK and socket
  as the daily capture. Respect the [serial access rule](https://www.baostock.com/blacklist).
  Wait for the daily job to close its connection. Run a small
  contract check before resuming the fixed list. Each version is
  local to the evidence host and independently verifiable. No paid access.

## What would count as corroboration

Check the vendor's labels against the expected 48 five-minute endpoints
from 09:35 through 11:30 and 13:05 through 15:00. Require strict
chronological order, no duplicate stamps and a common session day.
Check all transport and observation counts. Compare the session sum in
shares with [Tushare daily volume](https://tushare.pro/document/2?doc_id=27)
in lots times 100. Report mismatches with no fitted
conversion or data-dependent tolerance.

Distinguish a complete set of explicit zero volumes through 10:30
followed by positive activity, absent early rows, earlier activity,
and activity entirely absent. Show the first positive interval for
the independent normal controls and for the known delays. Reconcile
the precise calendar hours, issuer evidence and memo claims separately.
Positive volume from 09:30 to 09:35 cannot establish a fill at 09:30.
A missing bar cannot prove a halt. Preserve source disagreements and
the original failed admission and masks. No signal or simulation.
