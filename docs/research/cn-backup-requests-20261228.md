# Bounded check of existing Tushare backup data

December 28, 2026 in China. Follow the
[paired field plan](cn-backup-fields-plan-20261228.md). On the
licensed server, the 367 pairs include 282 before the chosen
boundary and 85 on 65 later dates. Two pairs occur in 2018,
one in 2019 and 82 in 2020. The 85 include 8 zero displays,
13 unrestricted rate issues, 49 combined rate and capitalization
issues and 15 share conflicts. The existing paired records and
sessions were verified. No duplicate request key was found in
the existing C1 response archives.

| Frozen scope | SHA-256 |
| --- | --- |
| Selection | `0ce67f2691869c20fae3680473a9701e520086587643a06876f0f3032f75b6a1` |
| 170 ordered request keys | `4d302344db149a4606f24c52ed8ced99e0fe6468914df18c493df2f4e5b27901` |

- Check first for the two original May 31, 2018 observations
  on 600432.SH and 600433.SH. One existing permission, no
  paid option or trial. If accepted, verify both before
  considering the other 168. No requests outside the
  [published table](https://tushare.pro/document/2?doc_id=255).
  Date and symbol must match precisely. Keep zero and absent
  distinct. Stop on refusal, redirect, error, unexpected
  type, incomplete schema or repeated row. No re-request
  after a failed or incomplete response.
- Single serial client, one request per exact symbol-date.
  Wait at least 1.25 seconds between requests and stop
  after 170 calls even if all are empty. At most 64 KiB
  each and 11 MiB overall. Keep a minimum 12 GiB plus 64 MiB
  free. The seven requested columns are code, date, close,
  turnover, total shares, floating shares and volume. No
  other articles, real-time data, prices for trading, P&L,
  new subscription, credentials or restricted years.
- Check unadjusted price to the printed precision. For
  shares, the provider identifies 100 million shares per
  unit. Keep a missing or indeterminate precision explicit.
  For turnover compare the original percentages, retaining
  the provider display resolution as an observation.
  Preserve volume as printed. Do not infer its unit by
  dividing through another provider. No primary assertion
  based on undocumented volume units. Check the original
  cases and peers separately and retain all conflicts.
  Private evidence only. Conda deepstock.
