# Earlier issuer disclosures for the two residual turnover dates

December 28, 2026 in China. The [preceding windows](cn-paired-share-earlier-plan-20261228.md)
have **764 dated documents** across 29 pages. All four
companies have a candidate under the existing release term.
Only three have a specific proposed circulation date in
these six candidates. The [documents](cn-paired-share-releases-results-20261228.md)
allow a test of the two matched pairs without adding a
new price source.

## Original coverage

The [two-host inventory](../../scripts/cn_preceding_share_inventory.py)
checks the local directories and older raw store. On the
server 13 of 14 responses for the four codes used a filter.
The other covered a single day in October 2015. All seven
quantitative pages belong to the existing, later 56-issuer
window. No complete earlier day was duplicated. Use the
previous organization and stop the day before the current
window, with a separate request for each calendar year.

| Code | First period | Second period | All records | Selected |
| --- | --- | --- | ---: | ---: |
| 002357 | 2012 | 2013 through March 16 | 138 | 12 |
| 002358 | 2012 | 2013 through March 16 | 84 | 14 |
| 601126 | 2019 | 2020 through June 24 | 160 | 40 |
| 601127 | 2019 | 2020 through June 24 | 382 | 111 |

The [first interval](../../scripts/cn_preceding_share_windows.py)
covered 108 entries on four pages. All eight intervals
reconcile to 535,452 bytes of public responses. Keep
all original metadata. A path date matching the public
China day does not establish a time of day.

## Public readings

- The [title screen](../../scripts/cn_preceding_share_titles.py)
  selected 177 documents. Thirteen existing local copies and
  [164 additional documents](cn-paired-share-preceding-files-20261228.md)
  account for every selected path. The first six release
  candidates total 1,628,132 bytes. All new copies together
  total 170,207,376 bytes. [Receipts](../../scripts/cn_preceding_share_files.py)
  verify the attempts, hashes and response dates. The complete
  capture SHA-256 is `37db32f7e445f40c3e8d58331d2252d13c8c61a8f007da43a53750d238fb5f06`.
- Both [page readers](../../scripts/cn_preceding_share_readings.py)
  complete all 177 files. Of 9,788 pages, 9,150 agree in
  nonempty normalized text. Another 315 have an empty
  result on at least one reader and 323 have two different
  nonempty readings. Preserve 35 movement candidates and
  34 class-table candidates including overlaps. No
  numerical agreement inferred from a keyword.
- Directory request SHA-256 `cfb9c2019a278f4c4100cfbf5958c7ad84ff2401446e98538dd36ba433090b11`.
  Six-file text SHA-256 `0474465d33b5d0cc4e602e2682b40a483069531cd12d88ff23ecbc9db3b4ca12`.
  All readings SHA-256 `52dfc50eeaa67354b9ca3689570f9a30cc26a7fa0e2b43a1ebc6f3020ecf197d`.

## Offline replay in Conda deepstock

On the server use the existing public verification receipts
and no new requests.

```bash
python -B -m scripts.cn_preceding_share_inventory server --save
python -B -m scripts.cn_preceding_share_inventory request --save
python -B -m scripts.cn_preceding_share_titles server --save
```

On the quantitative computer use the existing pinned PDF
readers and the same verified public assignments.

```bash
python -B -m scripts.cn_preceding_share_inventory quantitative --save
python -B -m scripts.cn_preceding_share_windows --first --save
python -B -m scripts.cn_preceding_share_windows --save
python -B -m scripts.cn_preceding_share_titles quantitative --save
python -B -m scripts.cn_preceding_share_files --first --save
python -B -m scripts.cn_preceding_share_files --save
python -B -m scripts.cn_preceding_share_readings --first --save
python -B -m scripts.cn_preceding_share_readings --save
```

Keep the original admissions, schedules and sealed sample.
No replacement, subscription, trade or performance test.
