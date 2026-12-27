# Document scope for the historical paired share review

December 28, 2026, China. The [complete directories](cn-paired-share-windows-20261228.md)
returned 2,120 dated records on 97 pages for 56 issuers.
SHA-256 `a211ca564ceda477cc45692829ebc981161598acede185825aa1c79f5dee9208`.
The complete records include [603421 H1](https://static.cninfo.com.cn/finalpage/2020-08-26/1208246295.PDF)
as well as the original summary. All 56 expected publication
dates include a standard full report. The 600593 peer also
has a later [original interim report](https://static.cninfo.com.cn/finalpage/2020-08-28/1208280346.PDF)
with a subsequent version date on the stored income row.
Keep both public dates and preserve the later version warning.

- Select 449 dated public paths using the frozen
  [title reader](../../scripts/cn_paired_share_titles.py).
  Include 116 ordinary periodic titles, four nonstandard
  titles and 329 other notices. Cover capital changes,
  distribution, conversions, restrictions, issuance,
  employee options, cross-listings and repurchases.
  Preserve proposals, cancellations, corrections and
  same-day notices. Do not infer an effective date, amount
  or class from a title. Retain the excluded 1,671 entries
  separately. A keyword screen can miss a relevant notice.
- Check old receipts on both hosts. Fifteen already exist
  on the quantitative computer and four on the server.
  No overlap. New public documents stay on the quantitative
  computer. Only public receipt metadata crosses machines.
  Titles SHA-256
  `c3636487df70f686f1b4a2a77dc4a5c25f902fd8c84afd1126bdf21f3076d861`.
  Assignment SHA-256
  `077d0460b85102dbcfd87c426758589c0b4ed71d28a2468b042cabba0476e7de`.
- Inspect the five missing ordinary periodic documents for
  002357, 601126 and 603421 first, indicated 5,464 KiB,
  SHA-256 `119e412365cc1ca197288a5733d49e370a065f92b07465c6cbd39b79c7645c05`.
  Stop and verify those receipts within 24 MiB. The full
  missing list includes those same five files exactly once.
  It has 430 paths and an indicated 418,944 KiB,
  SHA-256 `5ee621468f430e57338ca76164c69ccb0deddfbb7663b2de31613df353a09d7d`.
  Directory sizes guide planning only.
- At most 430 single public GETs, one per exact CNINFO
  path. Cap a body at 40 MiB and the combined decoded bodies
  at 768 MiB, preserving 12 GiB plus 64 MiB free. Serial
  retrieval at least 1.25 seconds apart. Check the first
  receipts before further collection. Stop on response,
  format, budget or digest failure. Record attempts and
  preserve incomplete results. No retry or redirect.
- Keep reproduction offline by default. Conda deepstock.
  No subscription, credentials, purchase, orders, strategy
  input change, historical substitution, sealed data test,
  execution assumption, return comparison or ranking.
