# Cross-checking exceptional daily inputs to C1

December 27, 2026. The [rolling audit](cn-turnover-window-plan-20261227.md)
found 284 daily volume and turnover disagreements and 107 market value
disagreements on 342 unique development dates and securities. In
particular 219 discrepancies concern 002563.SZ and 38 concern
002862.SZ. This fixed follow-up is conditional on that observation.

1. Include all 342, plus nine quoted zeros, 15 invalid share records
   and the sole quoted date for which only a master key supplies
   a bar. Keep the four [earlier trading disagreements](cn-status-results-20261227.md)
   separate. Verify the daily evidence register
   `b46731453432f37adc50de8d1ce5fb3a67d386dd8d641d2d5c62175545582b95`.
   Use one same-day and same-exchange control per case. Select the
   next higher quoted exchange symbol, wrapping without replacement,
   with a normal positive rate and no arithmetic discrepancy,
   withheld opening, dated-key substitution or interval tie. Keep
   identity effective dates. No investability filter.
2. On the [same free archive](https://www.baostock.com/mainContent?file=stockKData.md)
   verify the date, code, unadjusted close, share volume, turnover,
   adjustment mode and both daily status flags. Use the SDK, locks,
   serial rate and refusal handling of the
   [earlier check](cn-band-verification-plan-20261227.md). No current
   data, next-day observation, return field or inferred missing row.
   Merge consecutive exchange dates only within the selected keys.
   Start with the first case and first control of each category,
   retaining distinct intervals. Check structure before continuing.
3. Use the [daily volume definition](https://tushare.pro/document/2?doc_id=27)
   and [shares and rates](https://tushare.pro/document/2?doc_id=32)
   in their own units. Compare each field separately. Distinguish
   share precision from whole-lot rounding. Check interval overlap
   at the displayed precisions and exact market-value identities.
   Retain a changed date, disagreement or missing rate. Separate
   contemporaneous inputs from anything available later. Document
   dates with the largest concentrations using public issuer evidence
   where available. Retain all previous constraints.
4. The providers may share sources. No replacement values, investments,
   scoring, reconstructed returns, extra services, trading, sealed
   data or production changes.
