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

## Availability check, December 27 in China

The full daily request finished. The first request for each combination
of exchange and target class used eight groups, eleven dates through
2017, including ordinary controls. Every minute request completed with
an empty result. Keep the eight actual receipts under
`540aa426332fee7913157b1fb235a0f0bcad9e81610530f788b70e307e8f9f13`.
These are missing observations. The [current platform description](https://www.baostock.com/mainContent?file=home.md)
lists January 3, 2020 as the stock minute boundary. The downloadable
manual includes an older summary showing January 2, 2019. Check the
actual range before making more requests.

- Keep all 5,416 rows. No substitution of dates, control or coding.
  Stop further unsupported requests through 2018. Keep unrequested,
  successful but empty, and partially observed rows separate.
- For 2019 and 2020 take the earliest and latest planned sessions by
  exchange and year, then all four disputed days during these years.
  The twelve original requests have order hash
  `69cac4cbf9e690f5e53838dc91e8a589ac6c3cba9c985b8f46035ce5f706016c`.
  Keep those observations even if they do not support an expansion.
- Continue within a year only on evidence of a valid response with
  actual observations in that year. Keep all planned groups of a
  supported year. Recheck all earlier contracts. If none of the
  target years has data, stop there. Do not infer a source-wide
  absence from this probe. Continue with dated public sources.

The five 2019 requests returned no observations. All seven 2020
requests returned 48 bars each. The twelve-response set has SHA-256
`b68901df1f3c14d645eda8f411c2a2a73c854e3b8b729ee6521c0ad2bf0b10d4`.
The available scope retains the two earlier checks and requests
only the other 117 planned 2020 dates. The complete order of 137
requests has SHA-256
`57d5773b21b4877589559df42973c38a90d669ff14bec2a22ed32e5025ab23b0`.
Completion of this limited set cannot establish the original 5,416-day
coverage target. All primary cases and unresolved controls remain in
the audit.
