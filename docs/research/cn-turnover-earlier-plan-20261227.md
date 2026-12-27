# C1 earlier single-day indicator controls

December 27, 2026. The [2020 comparison](cn-turnover-intraday-results-20261227.md)
omitted five older observations, including four rate objections.
The separate [indicator review](cn-indicator-identity-results-20261227.md)
shows one older capitalization disagreement and the
[calendar review](cn-turnover-alignment-results-20261227.md)
finds no alternative daily bar within two sessions for the
rate objections. Do not infer that a provider used a particular
price or volume from arithmetic alone.

1. Freeze all five dates with their exact, already selected
   peers. Confirm the same day, board and venue. Retain both
   daily observations, both original denominators, both rates,
   the original indicator close and both original market amounts.
   The ordered ten observations as five pairs have SHA-256
   `f696e7a662430a9083a28c6c2b22c14982379b9413409d173e795755a2252668`.
2. Respect each exchange's historical closing rules. The
   [Shenzhen rules](https://www.szse.cn/disclosure/notice/general/t20060515_499577.html)
   already had a closing call from July 2006. The
   [Shanghai change](https://www.sse.com.cn/aboutus/mediacenter/hotandd/c/c_20180806_4607055.shtml)
   took effect on August 20, 2018. The Shanghai dates in 2014
   cannot be treated as missing auctions. The eligible pairs
   have SHA-256 `66318cc955c107bd597d62df5e92f919e458c6ee3998ca6d996e2fd521bc3591`.
   Run the existing restricted [daily auction](https://tushare.pro/document/2?doc_id=354)
   verification for the earliest pair first. Check the response
   and its status before the remaining two eligible pairs.
   At most six requests for instrument, date, close, shares and
   amount on the original host under existing entitlements only.
   Preserve an empty or partial response. Stop on refusal or
   mismatch. Keep local receipts, restricted files and reserve
   checks. No minute quota, new service or background job.
3. Independently derive integer volume bounds from the two
   reported rates, require the rate intervals to intersect,
   then classify the reported daily volumes relative to that
   interval. Compare closing volume and both daily amounts
   less closing volume where supported. Compare auction amount
   to the reported quantity times its price, allowing for
   original amount precision. Run the identical tests on peers.
   Check the six-decimal secondary rate at its printed precision
   and at four-decimal precision separately. A close difference
   cannot explain a quantity disagreement.
4. For both earlier Shanghai samples, check announcement timing
   around share changes or other public explanations using
   issuer or exchange originals. Compare dated share counts and
   the direction and size of an implied difference with printed
   restrictions or releases when present. Keep a lead distinct
   from a verified document. Do not project later disclosures
   backward. Never authorize a historical fix or a transaction.
5. Remain in the development archive. No returns, strategy,
   rank, broker or production panel change. Preserve unresolved
   cases and all previous proofs, including the 2020 controls.
