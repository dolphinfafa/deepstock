# Checking both supplied limit fields across quoted sessions

December 26, 2026. The [first-listing check](cn-first-session-plan-20261226.md)
found a recurring half-fen difference on the lower side and three
extremely wide pairs even on quotations within the range. Extend the
check to all 5,977,679 quoted development security-days. Leave original
band, date and status fields unchanged. No portfolio or performance use.

1. Work only from the registered common sessions and historical share
   class mappings. Reconcile quoted dates, 395 outside cases, 337 on
   the listing date and the 58 with existing notices. Compare listed
   controls, all older quotes, and the 108 cutoff, 108 first and 432
   subsequent monthly sessions separately. Identify securities with
   365 calendar days of seasoning on each specific observation.
2. Using the same provider's raw daily reference price in whole fen,
   check both upper and lower prices against 110/90, 105/95, 120/80 and
   144/64 percent pairs. Apply arithmetic half-up rounding to each
   endpoint independently. Treat sub-fen references, missing references,
   unmatched pairs and ties between formulas separately. Distinguish a
   displayed pair of CNY 100,000 and CNY 0.01 without inferring its meaning.
3. Preserve the discrepancy where the supplied pair is consistent only
   with rounding the **size** of a 5% or 10% change and applying that
   rounded change on both sides. Test the two conventions at exact
   half-fen boundaries in integer arithmetic. Report exact cases where
   equality to a raw endpoint differs from equality to the arithmetic
   comparison, including opening dates and known delays separately.
   Check for shared endpoints, disagreement on being in range and
   agreement on open-equality. Do not estimate thresholds.
4. Do not classify ST from a limit. The [historical Shanghai rules](https://www.sse.com.cn/lawandrules/sselawsrules/repeal/rules/c/10635595/files/7fa9138e76f14163b708c8c2df15a0cf.pdf#page=10),
   [risk board notice](https://www.sse.com.cn/aboutus/mediacenter/hotandd/c/c_20150912_3988629.shtml)
   and [Shenzhen explanation](https://www.szse.cn/www/investor/knowledge/stock/deal/t20210127_584469.html)
   motivate formula comparisons only. A suspended listing, special
   session, ex-rights reference, minimum price step or different venue
   rule needs its own corroboration. A match cannot establish
   tradeability or the correct official price.
5. Keep the natural overlap with first-day, disputed-time and known
   delay sets. Record receipt hashes and independently test on
   synthetic cases. Do not change historical data, C1 admissions,
   trading masks, registered fees, evaluations or sealed coverage.
