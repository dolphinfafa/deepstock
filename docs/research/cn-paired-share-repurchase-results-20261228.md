# Why 601126 has two different unrestricted counts

December 28, 2026 in China. The
[annual filing](https://static.cninfo.com.cn/finalpage/2020-03-27/1207408953.PDF#page=40)
and the [June completion notice](https://static.cninfo.com.cn/finalpage/2020-06-12/1207919637.PDF#page=3)
use different classifications for repurchased shares.
The end-2019 classes match the daily fields for every
one of 139 observations from disclosure through October
23, 2020. In the June notice the repurchase account is
included in unrestricted shares. The June proportions
and quantities are internally consistent.

## Read each document in its own terms

- The June notice on page 2 identifies the July 9, 2019
  first purchase of that round and its June 10, 2020
  completion. The completed purchase equals the difference
  between the two account columns on page 3. The other
  three share classes remain unchanged. The restricted
  count is explicitly zero on both sides.
- The two readers agree on the four classes, two amounts
  per class and eight proportions. The separate narrative
  says the capital structure did not change. Retain the
  dedicated account within the unrestricted amount on
  this page. Neither daily reported issuer totals nor
  allocation amounts establish that definition on other
  dates.
- The total, post-purchase account, excluded amount and
  resulting distribution base reconcile to the [later
  dividend and interim statements](cn-paired-distribution-results-20261228.md).
  The [dated repurchase trail](cn-paired-treasury-timing-results-20261228.md)
  distinguishes the earlier balances.

## Test the archive without rewriting it

For each [earlier table](cn-paired-share-reported-results-20261228.md),
compare the original source record for each class with
the corresponding field-specific verification digest.
Compare both endpoint states. Check the precise disclosure
and period clocks along with the nearby market sessions.
Retain disjoint runs. Only comparisons move between hosts.

The June notice's fully unrestricted split matches the
earliest 57 available days of the selected history on
601126, January 2 to March 28, 2019. None of the later
observations in the selected series has this complete
split. The October 23 basic, second and fine comparisons
fail with the fiscal unrestricted figure and full volume.
With the June unrestricted count only the second comparison
at four-place width passes. See [both daily quantities and
the closing auction](cn-paired-share-quantity-results-20261228.md).
No frequency or eligibility inference follows.

## Offline verification

In Conda deepstock on the quantitative computer run
[the repurchase check](../../scripts/cn_paired_fiscal_repurchase.py)
after the physical and fiscal checks. On the server
verify both pinned comparison packets and run
[the date comparison](../../scripts/report_cn_paired_fiscal_counts.py).

```bash
python -B -m scripts.cn_paired_fiscal_repurchase --save
python -B -m scripts.report_cn_paired_fiscal_counts --save
```

- Repurchase SHA-256 `82df587d54e264d293c6e423c403a2f7080812b6cff2e26b3c606c7b84fd424d`.
- Daily comparison SHA-256 `68fa936d75bab3ebc83635f28303807b0c135d8208b58c8c4ca0c13afd88790e`.

No vendor request, expense, raw data movement,
execution or change to either historical admission.
