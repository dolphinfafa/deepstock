# G10 comparison of halt warnings and resumption updates

December 27, 2026. In the 14 operating sessions from December 7
through 24, **strict matching covers 94 of 138 distinct public
halt keys** in the three market comparisons. The 89 explicit
resumption times on matched rows agree with the last trade time
in the local feed. In all 89 the corresponding time reached the
computer **after** that stated time. The alert and the notice of
resumption answer different questions. The service remains useful
for diagnostics. It cannot establish complete NYSE halt coverage,
a timely resumption or an executable trade.

This is an operational [G10 check](us-halt-coverage-plan-20261227.md)
within the earlier [14-day collection pilot](us-live-receipts-20261226.md).
It has no filing, position, price or return joins and does not
open the 2025-26 event evaluation. No trial, investment decision,
account, collector, schedule or trading rule changed.

## Two different sources

The [Nasdaq Trader service](https://nasdaqtrader.com/Trader.aspx?id=TradeHaltRSS)
includes other exchange-listed issues. Its [definitions](https://www.nasdaqtrader.com/Trader.aspx?id=tradehaltcodes)
allow fractional seconds, distinguish quotation and trading
schedules, and describe changes to reason codes. Compare the
exchange's historical table on the [NYSE halt page](https://www.nyse.com/trade/trading-halts).
An initial direct request from the quantitative computer returned
HTTP 406. That is an unavailable response. The browser's historical
exports succeeded with the dates and each market selected explicitly.
One duplicate Arca export was identical. Count that source once.
The three table checks cover all export fields except company name
on every original row. The full downloads also have byte hashes.

| Market and public file | Original rows | Unique keys | Feed keys | Strict keys | Suffix diagnostic only | Public residual | Feed residual |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [NYSE](https://www.nyse.com/api/trade-halts/historical/download?symbol=&reason=&sourceExchange=NYSE&haltDateFrom=2026-12-07&haltDateTo=2026-12-24) | 77 | 75 | 66 | 36 | 28 | 11 | 2 |
| [NYSE American](https://www.nyse.com/api/trade-halts/historical/download?symbol=&reason=&sourceExchange=NYSE%20American&haltDateFrom=2026-12-07&haltDateTo=2026-12-24) | 33 | 33 | 30 | 28 | 2 | 3 | 0 |
| [NYSE Arca](https://www.nyse.com/api/trade-halts/historical/download?symbol=&reason=&sourceExchange=NYSE%20Arca&haltDateFrom=2026-12-07&haltDateTo=2026-12-24) | 30 | 30 | 30 | 30 | 0 | 0 | 0 |
| Total | 140 | 138 | 126 | 94 | 30 | 14 | 2 |

Keep American versus AMEX as an explicit comparison assumption.
The [history of the American exchange](https://www.nyse.com/american-stock-exchange)
is context. It provides no guarantee about the feed label. The
39 generic Non NASDAQ keys remain separate. There are also 1,007
NASDAQ keys. No exchange label was inferred from the symbol.

The [clock plan](us-halt-resolution-plan-20261227.md) keeps every
original symbol and market. Raw clock strings agree zero times.
No strict pair is identical at full precision either. Require the
RSS timestamp to lie in the one-second interval beginning at the
NYSE display. This does not prove a truncation convention. Do not
search the next or preceding second. Two main-market regulatory
keys each have two public versions. These account for the excess
of 96 matched public rows over the 94 strict keys.

| Initial reason on unique strict keys | NYSE | American comparison | Arca |
| --- | ---: | ---: | ---: |
| Volatility pause, M | 26 | 23 | 30 |
| News pending, T1 | 4 | 4 | 0 |
| News dissemination, T2 | 1 | 0 | 0 |
| Regulatory concern, H11 | 5 | 1 | 0 |

All 96 matched rows correspond to the first reason. Only 82
match the last code. Of the 96, 89 give a date and time, four
refer to a subsequent halt and three have blank resumption fields.
Of the seven without explicit times, six have a trade time at
the end of the RSS comparison. Leave all seven out of the time
denominator. Only one of the 89 explicit times was present at
the first alert. This arrival was itself late.

## Secondary symbol conventions

The [secondary check](us-halt-symbol-controls-20261227.md) is
exploratory. It compares same-second differences under the
[NYSE symbology specification](https://www.nyse.com/publicdocs/nyse/data/NYSE_Symbology_Spec.pdf)
and [Nasdaq's convention matrix](https://nasdaqtrader.com/Trader.aspx?id=CQSSymbolConvention).
They describe several protocols and do not mandate an RSS format.
The 30 single-candidate comparisons encompass 25 units, four
preferred shares, and one warrant. Of these 29 are consistent
with the integrated platform suffix and one with ACT/CTCI.
One further preferred issue has two candidates at the same
millisecond. Both remain unpaired. No spelling, permanent ID
or security was changed. All 29 explicit times on these 30
diagnostics also agree to the instant and were observed late.

The 14 remaining public keys include four mergers, three volatility
pauses, three news dissemination records, two pending-news records,
one corporate action and one regulatory concern. Twelve have a
successful poll within two minutes on each side. The other two
are before 04:00 Eastern. None has the identical raw symbol and
second under another recorded market label. Six have a previous
same-symbol observation without a known trade schedule, three
of them on the same date. No conclusion about continued suspension
follows from that absence. A polling gap, a different convention,
a later news state and an event omitted by a service are separate
possibilities. This public history is a bounded comparison, not
an estimate of general recall.

## What could have been observed in time

Replayed 13,154 retained calls using the original file checksums,
request and receipt times, status, body digest and namespace.
There were 13,146 successful receipts, seven HTTP errors without a
response and one timeout. Among successes there were 13,118 distinct
payload hashes. All 772,053 RSS items parse. Of them 608,398
carry an in-scope source date and 163,655 refer to other dates.
The latter were excluded. No key appears twice within one poll in
the selected dates. The original 1,172 keys and all 2,092 recorded
resumption updates including first and last observations agree.
There are 1,187 changes across 1,160 keys and 45 keys with changed
reasons. The replay preserves changes even if no resumption was
added. The operating calendar includes the December 24 early close
at 13:00 Eastern. Alerts outside the regular session are included.

| Feed label | Keys | First warning delay, median seconds | Over 120 seconds | With reported trade time | First such schedule already past |
| --- | ---: | ---: | ---: | ---: | ---: |
| NYSE | 66 | 74.72 | 14 | 64 | 64 |
| AMEX | 30 | 61.04 | 7 | 29 | 29 |
| NYSE Arca | 30 | 69.60 | 1 | 30 | 30 |
| NASDAQ | 1,007 | 63.98 | 68 | 1,001 | 976 |
| Non NASDAQ | 39 | 67.41 | 0 | 39 | 39 |

The [receipt check](us-halt-clock-controls-20261227.md) measures
the warning against the displayed interval for each strict row
with an explicit trade time. Of the 89, 88 were first observed
during the interval, all more than two minutes before the reported
end. One was first observed 210.88 seconds afterward. The latter
was a volatility pause. The 29 explicit secondary comparisons
each had a warning inside the displayed interval.

The first quotation and trade schedules in this strict group both
arrive after the displayed trade time on all 89 rows. The median
delay of the matching trade schedule is 64.55 seconds, ranging
from 12.07 to 7,953.30 seconds. The median for the secondary
29 is 70.72 seconds. Even the RSS generation timestamp of the
matching update is late on all 89, by at least five seconds.
Neither generation nor local receipt is necessarily the time of
the venue's original announcement. No change in the schedule
value within these 89 or 29 cases reverses this result.

Across all successful polls, publication is later than local receipt
on 89 calls, by at most 1.092 seconds. These polls are separate
from the 89 matched rows. The [two-second sensitivity](us-halt-clock-controls-20261227.md)
leaves all 89 and 29 trade-time conclusions unchanged. No clock
correction has been applied.

## Verification on the quantitative computer

Run in the `deepstock` Conda environment with `--save`. Keep
the original historical exports under the local, ignored directory
`artifacts/takeover-20261224/venue-halts50`. Each module runs
offline. The databases are opened read-only. Only the private
derived evidence is stored. The initial replay serialization
omitted two required safety fields and failed closed. The corrected
full replay gave the identical evidence hash after both fields were
included and validated.

| Evidence | SHA-256 |
| --- | --- |
| NYSE | `92fccc7b5a80ef4e087ec0cc69acb45cb74b10b0fe9fdf82819dc3e34e65ac09` |
| NYSE American | `b8e2c9cc135aaea19a6a40fbd0abc5124dea6be692a0f530e8c1a9c7e91e3cad` |
| NYSE Arca | `dc30ec978504ffce7f98b6681c352ba9e6f900e4f8f97a0bef856e81642a24fc` |
| [All receipts](../../scripts/report_us_halt_replay.py) | `a77550b51fe457a5fea5e096a5c5e9318899248057ca9e78ea3e7ef35ccef588` |
| [Market comparison](../../scripts/report_us_halt_coverage.py) | `7691174510e2ab88a5fce2b7205128673d8d5b8dbef5e75493d92b4387c7a7e7` |
| [Timing comparison](../../scripts/report_us_halt_timing.py) | `d1f760b5e2b1c999d5e6f180dda55ced8a61ee7e869718edda4c4049734f7a53` |
