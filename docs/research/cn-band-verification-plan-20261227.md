# C1 cross-check of the exceptional reference prices

December 27, 2026. This is a follow-up to the
[paired reference plan](cn-band-paired-plan-20261227.md).
Exploration of the original 193 unexplained pairs found a clear
split. All 70 with changed adjustment factors are in Shenzhen.
Their upper endpoints match 110 percent of the daily reference
and their lower endpoints match 90 percent of the last session's
actual close. All 121 with unchanged factors are in Shanghai on
six Fridays in November and December 2014. The remaining two
have no immediately adjacent close in the comparison. These
observations motivate this review. They are in-sample.

## Additional checks fixed before the external comparison

1. Use all 349 exceptional cases in the earlier
   [reference register](cn-band-results-20261226.md). For each
   include one comparison on the same date and exchange, outside
   the entire original exception and outside-band register. In
   ascending case code order take the next higher quoted
   development code, wrapping within the exchange, without
   replacement on each date. Keep original identities and dates.
   Recheck both endpoint calculations separately against the
   prior close and the daily reference. Do not swap either.
2. Request only date, symbol, unadjusted previous close, trading
   and ST flags in the [daily archive](https://www.baostock.com/mainContent?file=stockKData.md).
   Use one day per request, one serial connection and the
   [same public client and rate limits](cn-status-source-plan-20261226.md).
   Start with the first changed-factor case, the first unchanged
   case and the three December 5 observations. Verify the schema,
   dates and original flags before continuing. Preserve missing
   and sub-fen values, disagreements and refusals. Do not request
   a current closing price, a return, or a subsequent observation.
3. For the 70 changed-factor cases, seek issuer notices of the
   applicable distribution or other action, dates and terms. Use
   the previous 30 calendar days through the date in question
   from [CNINFO](https://www.cninfo.com.cn/). Pin the historical
   issuer keys, all titles, and select implementation or ex-date
   notices. Keep missing, correction and cancellation titles.
   Distinguish record, ex, payment and tradable share dates. Where
   the published distribution supports the computation, compare
   earlier gross cash and shares with the exchange calculation in
   [the older rules](https://www.szse.cn/disclosure/notice/general/t20060515_499577.html)
   and the [2012 revision](https://docs.static.szse.cn/www/disclosure/notice/general/W020180328432730577292.pdf#page=17).
   Keep exceptions and unclear quotation precision separate.
4. The original status ledger, masks, registered decision, failed
   admissions and sealed archive remain unchanged. No projection
   of a new band into a historical input. No return, ranking,
   portfolio, trial, automated task, payment or order.
