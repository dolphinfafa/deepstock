# G10 operational cross-check of US trading halts

December 27, 2026. The [original gap](us-sec-event-research-plan-20261208.md)
concerns coverage of NYSE listings in the Nasdaq Trader halt
service. The [completed pilot](us-live-receipts-20261226.md)
established 14 sessions of collection coverage on December 7
through 24. A covered minute does not prove every halt was present.

Use those 14 fixed operational sessions only. Do not join to
historical filings, securities holdings, decisions, returns, later
outcomes or the sealed development comparison. Stay within the
original pilot for receipt verification. No network call to the
Nasdaq feed, no historical query against that collector, new
schedule, provider access, subscription or trading. No inference
about a strategy from collection performance.

1. Check the [NYSE's public history](https://www.nyse.com/trade/trading-halts)
   for news and limit up/limit down. Compare only public historical
   rows with a stated trading date and a documented market. Preserve
   empty or unavailable responses. Never use a current-only list to
   infer past coverage. Keep NYSE distinct from NYSE American and
   Arca. Check [Nasdaq Trader's service description](https://nasdaqtrader.com/Trader.aspx?id=TradeHaltRSS)
   and original field definitions. If a published date range is not
   accessible, record the limitation. Do not infer a zero or a
   measured recall.
2. Independently verify the original local Nasdaq poll receipts
   in read-only mode. Check time zone, source dates, observed
   versions, duplicate keys, publication and resumption fields,
   actual successful poll coverage and changed records. Compare
   first observations with source timestamps. Keep future scheduled
   resumption times separate from the time of announcement.
3. Begin with exact symbols, raw times in Eastern, exchange and
   dates. Retain unmatched and conflicting records. No fuzzy
   replacement of punctuation or share classes. Report only
   bounded comparisons, not a general coverage probability.
   If the full denominator is unavailable, use individually
   verifiable NYSE publications as a separate positive control
   without treating them as a complete set.
4. Record any difference between simultaneous feed operation,
   coverage of a minute, the reported reason for a pause and
   operational availability of a valid alert. Never treat a
   future transaction time as evidence of earlier tradability.
   No change to any strategy, monitor, gate or database.
