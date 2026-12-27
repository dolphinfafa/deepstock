# From a turnover discrepancy to a dated public record

December 28, 2026 in China. All **56** issuers have a
confirmed historical organization and a dated full
periodic report before the disputed session. Directory
coverage permits a [page-level comparison](cn-paired-share-readings-plan-20261228.md).
It cannot establish unchanged shares between the period
end and the trading day. Keep all 28 cases and 28 peers.

## Source coverage

Begin with [23 disputed sessions covering 104 issuer-months](cn-monthly-field-uses-results-20261228.md)
in the normal quoted slice. Count each distinct issuer and
day as one. Include all five other disagreements outside
that slice. None of the 104 occurs on a signal cutoff.
The same-day, same-venue control in each original pair
is unchanged. No order, return, security selection,
updated denominator or retrospective price.

- The [56 windows](cn-paired-share-lookups-20261228.md)
  have 50 previously identified organizations. Six exact
  code and publication day requests supply ten records and
  five unambiguous full reports. Only an interim summary
  appeared for 603421. It identifies the date and directory
  candidate. The [all-category window](cn-paired-share-windows-20261228.md)
  then returned that exact summary and the [full filing](https://static.cninfo.com.cn/finalpage/2020-08-26/1208246295.PDF)
  as well as a different publication date for the same key.
- All 97 pages reconcile to 2,120 dated paths and
  1,464,074 response bytes. The first interval used two
  pages and had 36 entries. The later pass checked both
  retained pages as part of the 97. Every issuer has a
  standard full report on the earlier documented day.
  Check these by receipt in China time. No intraday
  publication time is inferred.
- One additional date difference matters. The 600593 peer
  has a [half-year report](https://static.cninfo.com.cn/finalpage/2020-08-28/1208280346.PDF)
  on August 28, 2020, before October 23, 2020. The two
  type 1 interim rows in the archived development response
  display that nominal day but a later actual revision
  date. The preceding date under the actual-date check
  was April 25, 2020. The extended search includes the
  entire interval. Preserve both sources and never move
  a figure from the later data version to August.

## Dated disclosures retained

The [PDF inventory](cn-paired-share-files-20261228.md)
contains 116 standard periodic titles, four nonstandard
periodic titles and 329 other notices. Five selected files
carry the session date. Keep them separate. The four marked
titles include an updated annual report and correction
notice for 002357, and a corrected report and summary
for 601838. A title is only a search aid. Among 1,671
excluded records, 135 have an alteration keyword and
30 have a cancellation, postponement or similar term.
These sets can overlap. Neither the selected set nor
completeness of a returned query proves that every action
is documented.

| PDF evidence | Files |
| --- | ---: |
| Reused on the quantitative computer | 15 |
| Reused on the server | 4 |
| Additional public documents on the quantitative computer | 430 |
| Total | 449 |

The first five requested files used 5,590,723 bytes.
All 430 including that initial group used 428,581,656 bytes.
The complete pass retains every attempt time and verifies
the 430 source hashes, recorded sizes, arrival times and
the separate 19 receipts. No repeated download. No
terminal refusal on this public set. Keep the distinct
[backup data refusal](cn-monthly-clock-results-20261228.md)
untouched.

## Offline verification

Use Conda deepstock on the archive server for the first
command, on the quantitative computer for the next four,
on the server for the assignment, then the quantitative
computer for the two receipt checks. Only public identity,
query bounds, path metadata and integrity information
move between the two machines. The [inventory](../../scripts/cn_paired_share_inventory.py)
and [filing verifier](../../scripts/cn_paired_share_files.py)
read the frozen receipts. No CLI acquisition switch.

```bash
python -B -m scripts.cn_paired_share_inventory --save
python -B -m scripts.cn_paired_share_lookups --save
python -B -m scripts.cn_paired_share_windows --first --save
python -B -m scripts.cn_paired_share_windows --save
python -B -m scripts.cn_paired_share_titles quantitative --save
python -B -m scripts.cn_paired_share_titles server --save
python -B -m scripts.cn_paired_share_files --first --save
python -B -m scripts.cn_paired_share_files --save
```

| Record | SHA-256 |
| --- | --- |
| Original pairs | `1b28caf9c306de7287d32e2a2730de06ce256188b7217ed7ec1bb03e3520425f` |
| Windows | `a211ca564ceda477cc45692829ebc981161598acede185825aa1c79f5dee9208` |
| Selected titles | `c3636487df70f686f1b4a2a77dc4a5c25f902fd8c84afd1126bdf21f3076d861` |
| Assignment | `077d0460b85102dbcfd87c426758589c0b4ed71d28a2468b042cabba0476e7de` |
| First receipts | `9c61d9890449e77806c9d0c0db68c5fd9e73174b5afc82f02d519d92a7d71e5c` |
| All new receipts | `d87eea4028efeff78b720ce233f431afbdc0af039041bc99e1eeb2f8629dd34e` |

No purchase, paid inference, change to any provider
account, ranking, admission, cost assumption, restricted
year or production task.
