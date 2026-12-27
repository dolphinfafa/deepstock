# 2024 H2 source reconciliation

December 28, 2026 in China. For the [117 retained filings](us-departure-source-scope-20261228.md)
the existing account supplied a unique nonempty text for
**117**, with a classification for **109**. Only **49** filings
have all distinct cited passages locatable in the SEC Item 5.02
section by the [fixed whole-passage check](us-departure-passage-plan-20261228.md).
Keep the SEC filing as the reference. Provider tags may help
locate documents to inspect. They cannot establish that a named
officer left unexpectedly.

## Delivery and selection

On the licensed server verify 348 archived replies, reuse four
for two issuer-days and acquire only the 230 missing observations
under the [fixed request list](us-departure-source-preflight-20261228.md).
All new requests completed between 18:04:19 and 18:59:39 UTC on
December 27, 2026. The 708,747 response bytes were measured at
collection. This supplies no historical delivery times. There
was no new subscription, taxonomy request or external inference.

Filter on the recorded issuer, day and accession. Exclude five
other text rows and five other disclosure rows on the same day,
plus 15 text and 14 disclosure rows for other dates in the older
intervals. The single shared SEC filing has a text but no matching
classification. Keep it in the denominator.

| Source check | Filings |
| --- | ---: |
| [Text](https://massive.com/docs/rest/stocks/filings/8-k-text) with a literal 5.02 heading and a word boundary | 98 |
| Including a word joined to the number | 117 |
| Section returned by the unchanged original extractor | 97 |
| Entire normalized section equal to SEC | 60 |
| Direct role and exit grammar in provider body | 10 |
| Direct grammar in extracted section | 9 |
| [Classification](https://massive.com/docs/rest/stocks/filings/8-k-disclosures) present | 109 |
| More than one classification row | 70 |
| A supporting passage with direct grammar | 8 |

These are marginal counts. The equal totals for different sources
do not establish the same filings. Among 230 matching disclosure
rows ten repeat a taxonomy path within a filing. All three levels
are populated in at least one row of each classified filing.
Distinct filings with a CEO departure tag number 12, CFO departure
21, executive officer departure ten and director departure 21.
These sets can overlap. There are also 29 with a CFO appointment
tag and 60 with an executive compensation change tag. The original
sample was selected on Item 5.02 wording. This is not an estimate
for all management changes or for the full 8-K population.

## Support in the original

All 230 passages meet the length floor. The provider text contains
139 complete passages across 87 filings, with 100 across 66 found
inside its extracted section. Count these at the row level. For
the separate SEC comparison remove two duplicate passages in
their own filings. Of **228** unique within-filing passages,
**125** occur in the normalized SEC section, **12** elsewhere
only in the normalized SEC body and **91** could not be located.
Retain all 91. An absent exact match does not demonstrate an
incorrect classification. A located passage may include a
negation, a condition or another role.

| Original SEC diagnostic | Filings | Same section | With passages | Any inside 5.02 | Only elsewhere | None located | All inside 5.02 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 117 | 60 | 109 | 82 | 5 | 22 | 49 |
| Direct role and exit | 10 | 7 | 9 | 8 | 0 | 1 | 6 |
| Negated triggers | 19 | 10 | 19 | 15 | 1 | 3 | 10 |
| Conditional triggers | 7 | 3 | 6 | 3 | 0 | 3 | 1 |
| Director without direct officer link | 15 | 9 | 15 | 10 | 0 | 5 | 7 |
| Appointment | 32 | 19 | 31 | 29 | 2 | 0 | 13 |
| Shared filing | 1 | 0 | 0 | 0 | 0 | 0 | 0 |

Rows overlap. The three middle location columns partition the
filings with at least one query. Among those 109 filings, 60 have
at least one unverified passage, including 22 without a single
match. Eight other filings have no queries. The original context
groups are descriptive. No role-specific correctness estimate
or independent truth follows from matching a normalized passage.

## Offline reproduction

In Conda deepstock, run the first two commands on the licensed
server, then the last on the quantitative host after verifying
the key-bound digest receipt. Keep raw files, row-level decisions,
names, categories and excerpts on the originating host. No new
network request is needed.

```bash
python -B -m scripts.capture_us_departure_sources --save
python -B -m scripts.report_us_departure_extracts --save
python -B -m scripts.report_us_departure_passages --save
```

| Verified record | SHA-256 |
| --- | --- |
| [Acquisition](../../scripts/capture_us_departure_sources.py) | `8b758bf149a6878793bdb9e089ff5b82614ec759bbf0fa4ff6016ce87e9d1c0d` |
| [Provider checks](../../scripts/report_us_departure_extracts.py) | `37c802ca5e80352e649bf58348ac31a3167583e5c30e93aedb45401d5d23723f` |
| Public keys and integrity receipts | `f9e2ce9d9da0f4a97f8bffcd70d9cc0e4581baa1c149ceb633851978c1c5a47d` |
| [SEC comparison](../../scripts/report_us_departure_passages.py) | `4ba373722e7ce3b76b0c883a7643e4418f2f62dad3650a50c09a032c6637eb27` |

Keep the [H2 decision](sec-m3-development-20261224.md), 2025-26
holdout and separate live observation pilot unchanged. No outcomes,
new variant, trial or portfolio decision. An [offline follow-up](us-departure-coverage-plan-20261228.md)
can distinguish lost headings from other differences without
changing any existing result.
