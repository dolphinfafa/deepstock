# Coverage of the additional C1 listing searches

December 28, 2026 in China. The quantitative computer
verified **271 new pages for 151 missing intervals**,
covering 1,974 calendar days. The [fixed intervals](cn-monthly-listing-directory-plan-20261228.md)
exclude the 1,189 retained dates in the
[earlier directory](cn-monthly-listing-names-results-20261228.md).
They contain 5,733 title entries, including unrelated
listings and other securities. This count cannot
establish issuer status, publication of a specific
name or the existence of a PDF.

| Prefix | Pages | Directory entries | Empty intervals |
| --- | ---: | ---: | ---: |
| First interval | 1 | 2 | 0 |
| First ten | 10 | 47 | 4 |
| Full 151 | 271 | 5,733 | 5 |

Of 151 intervals, 61 required one page, 62 required
two, 26 required three and two required four. Each
first page appears exactly once, even for an empty
result. The Windows and Linux checks reproduce the
same list of search dates independently. The public
requests used one serial connection, fixed search
terms, a separate ledger and the retained query and
response digests. All 271 attempts match their saved
pages. Both prefixes were verified before proceeding.
No earlier HTML or ownership request was repeated.

Original page bodies stay on Windows. The next check
matches the specific issuer and the twelve days before
listing plus the listing day. Preserve every cancellation,
replacement, non-document and same-day notice. The
[public directory](https://www.cninfo.com.cn/new/index)
is a discovery source. This result says nothing about
the first historical availability of a filing.

## Offline replay

In Windows Conda deepstock run the [verification](../../scripts/report_cn_monthly_listing_directory.py)
using `python -B -m scripts.report_cn_monthly_listing_directory --save`.
The entry point does not access a network.

| Scope | SHA-256 |
| --- | --- |
| Fixed public dates | `78ed3ac38d106b3e3cef951b099e6e7aec03c57a7db0470f346696fc672fdce2` |
| First interval | `d0445becdaac989de566a7f4dd6124f1de0ae46c24970de7d97c56e1ccaa447b` |
| First ten | `a7e4f044d0ceb1c57eed7d3b17bff1aa61202026371bd9823c088ef41faabf08` |
| All intervals | `73ea560c76e384c3f65cb7735ff1da6b03df6f159af026cf4b06afb9993191d8` |
