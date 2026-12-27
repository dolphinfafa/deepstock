# Dated earnings revisions for two SEC exhibit exceptions

December 27, 2026. Both diagnostics are retrospective explanations
of [13 paired durations](us-attachment-checks-results-20261227.md).
Keep the original 200 events, 364 periodic receipts, ten earlier
checks, nine jointly supported pairs and the original 37 events
unchanged. The additional archive has eleven separate documents
on the quantitative computer, all free SEC originals. The first
three are periodic reports. The other eight are four 8-K filings
with their four linked 99.2 exhibits. No historical receipt
claim, trading test, portfolio, purchase or holdout access.

## Event 28, Western Digital

The [plan](us-spacing-exceptions-plan-20261227.md) uses three
existing originals. In the [announcement](https://www.sec.gov/Archives/edgar/data/106040/000010604024000003/ex991-pressreleaseq224.htm)
table 6, rows 26 and 27 both use quarter columns 4 and 10.
The [earlier 10-Q](https://www.sec.gov/Archives/edgar/data/106040/000010604023000010/wdc-20221230.htm)
agrees with the release for the prior quarter. The [new 10-Q](https://www.sec.gov/Archives/edgar/data/106040/000010604024000014/wdc-20231229.htm)
has four different values. Each statement agrees with the
corresponding EPS note and signed inline quarter facts.
The six-month columns are separate. Table indices are zero based.

| Quarter end | EPS in release | EPS in new filing | Common earnings, USD millions | Weighted shares, millions |
| --- | ---: | ---: | ---: | ---: |
| 2023-12-29 | -0.87 | -0.93 | -282 to -301 | 325 |
| 2022-12-30 | -1.40 | -1.42 | -446 to -451 | 318 |

Each value applies separately to basic and diluted EPS. For the
current quarter, total interest and other expense moved by -19
million. Tax and the preferred allocation did not change. The
signed quotient using printed figures rounds to each reported
amount. This identifies the arithmetic, without establishing a
cause for the current change.

For the prior quarter, Note 17 describes an accounting correction
involving lease transactions at Flash Ventures and equity method
accounting. The revision table at index 50 gives +4 million before
tax and +9 million of additional tax expense. The net change
of -5 million and both -0.02 EPS adjustments reconcile exactly
to the earlier columns. All six tested identities hold. No
revision is backdated to the release.

## Event 92, Discover

The earlier-only review was saved before examining the current
filings. Its [2023 first quarter original](https://www.sec.gov/Archives/edgar/data/1393612/000139361223000031/dfs-20230331.htm)
has USD 3.58 for both EPS kinds. The April 2024 release shows
3.55 for that quarter. Preserve both mismatches.

The [intervening review](us-intervening-revision-plan-20261227.md)
covered all four earlier Item 2.02 originals in its registered
interval. Each has exactly one visible link to exhibit 99.2.
Two independent HTML readers checked the dates and cells in
seven tables, including one with hidden empty spacers. The
following values apply separately to basic and diluted EPS.

| Filing or supplement | March 2023 | March 2024 | Position |
| --- | ---: | ---: | --- |
| [2023-04-19](https://www.sec.gov/Archives/edgar/data/1393612/000139361223000028/dfs20230331ex992.htm) | 3.58 | | Original release |
| [2023-07-19](https://www.sec.gov/Archives/edgar/data/1393612/000139361223000037/dfs20230630ex992.htm) | 3.55 | | 3.58 minus 0.03 |
| [2023-10-18](https://www.sec.gov/Archives/edgar/data/1393612/000139361223000047/dfs20230930ex992.htm) | 3.55 | | Same adjustment |
| [2024-01-17](https://www.sec.gov/Archives/edgar/data/1393612/000139361224000004/dfs20231231ex992.htm) | 3.55 | | Same adjustment |
| [2024-04-17](https://www.sec.gov/Archives/edgar/data/1393612/000139361224000028/dfs20240331ex992.htm) | 3.55 | 1.10 | Sampled event |
| [2024-05-01](https://www.sec.gov/Archives/edgar/data/1393612/000139361224000032/dfs-20240331.htm) | 3.55 | 1.10 | Current original 10-Q |
| [2024-12-23](https://www.sec.gov/Archives/edgar/data/1393612/000139361224000074/dfs-20240331.htm) | 3.50 | 3.25 | Amended 10-Q/A |

July 19 is the first confirmed revised value among the four
earlier supplements. It precedes the sampled event. The three
adjustment tables at index 10 all reconcile for both EPS kinds.
No inference is made about the earliest possible publication by
other channels. The later 10-Q and 10-Q/A have unique signed
facts in both periods, with statement and EPS note at indices
7 and 34. All four amounts change in the amendment. Neither
subsequent filing can validate the initial event prospectively.

## Reproduce without network access

Use `conda run -n deepstock python -B -m scripts.MODULE` on the
quantitative host. Use the retained receipts. No fetch flag is
needed. Private files retain source hashes and table evidence.

| Module | SHA-256 |
| --- | --- |
| `report_sec_spacing_revision` | `719a521ac4b1ffee64c1b7dd14a9a0fa028e6e5ba1de2ac7a5fb9e242e238cb5` |
| `capture_sec_spacing_supplement` | `eb90b5e7a279f516ca90d6a4a06aeb407e50dc0f3224cb770acdfdd88c132957` |
| `report_sec_spacing_versions` | `127bc606f7e8d508069264bfded9442c19f00ea0b8d77d8ade695c83010a71cc` |
| `capture_sec_intervening` | `6abf8cc2a2dbd5510ce9f441d10e6c4412444e32c19e05c25892b37f2e6cf7bb` |
| `capture_sec_intervening_exhibits` | `56d4afdf7c1eb30f79db2187ab4c08f986ce18f9b8b99d0c6e1b5d8aa8be5f60` |
| `report_sec_intervening_revision` | `f85a754bb6c2a6905bad5af979085d1022453cfa37ba800b1d3bbb06a538ac09` |
