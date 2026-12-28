# Turnover comparison on the fixed Shanghai sample

December 28, 2026 in China. Use the exact [earlier files](cn-monthly-gap-reference-results-20261228.md).
The three March questions and two controls have confirmed
the location and format of the public monetary field. No
comparison of monetary totals has been performed. The
remaining work is offline. Do not acquire additional inputs.

- Reopen all existing label pages, date responses and Parquet
  files in Windows Conda deepstock. Require the issuer and
  unit checks, including the amount column in ten thousand
  yuan, with two decimals on all 116 dates. Keep 60 headers
  and all 61 exact date spans. Do not use the turnover rate
  or a separate after-hours field.
- Verify the original [minute provenance](https://huggingface.co/datasets/neigezhu/china-a-share-1min-ohlcv/blob/ba589a11534825044fe5a6b84838f50ba8d8d188/metadata/source_provenance.json).
  Require unadjusted data, turnover in yuan and volume in
  shares. Read identity, minute, quantity and turnover only
  for the 116 exact dated records. Match the complete earlier
  quantity calculation for each. Retain zero contradictions
  and sub-fen precision. Reject nonfinite or negative amounts.
- Compare summed shortest decimal representations, without
  first rounding minutes. Use the public display's nearest
  interval including both ties and the separate truncation
  interval. Use a closed upper endpoint for a conservative
  truncation test. Test 1, 5, 10, 25 and 50 percent and the
  largest remaining minute as in the [quantity comparison](cn-monthly-gap-comparison-plan-20261228.md).
  Report straddling. Only hashes, counts and classifications
  may go to the server. No assignment to any missing minute.
- Recheck the daily side in the [server design](cn-monthly-gap-amounts-plan-20261228.md).
  Preserve disagreements. No model or execution change.
