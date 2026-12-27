# Verify the share indicator table against its own close

December 27, 2026. Keep exactly the [734 public comparison keys](cn-turnover-controls-plan-20261227.md).
Both original market values failed the share cross-product together
107 times. The other distributor's closing prices match the daily
table on every observation. This does not establish the price used
to form capitalization in the indicator table.

- Use existing Tushare access to the [same endpoint](https://tushare.pro/document/2?doc_id=32)
  in the development archive. Add only its own close, free_share
  and turnover_rate_f. The last two have a different definition.
  Compare that independent cross-product without replacing unrestricted
  shares. Use exact source decimals. Reopen all seven previous fields
  by day and code. Keep mismatches and an absent historical code.
- Follow the 144 disjoint date and symbol blocks of the paired check.
  Only the selected keys may be returned. Start with the same twelve
  probe calls. Use a single serial client, one second minimum interval,
  verified captures and no retry of a refusal. No approval change,
  new endpoint, credential, service, paid trial or subscription.
- Check whether the printed close explains the originally inconsistent
  market capitalizations at the original precision. Compare both
  turnover fields with volume on their own definitions. Report source
  differences by case group and on the October 23, 2020 cluster.
  Keep date-specific results, versions and diagnoses separate.
  No rankings, portfolio outputs, holdout or strategy adjustments.
