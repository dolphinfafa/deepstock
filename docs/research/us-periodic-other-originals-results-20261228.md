# All 122 missing originals on the other 17 issuers

December 28, 2026 in China. **61 new comparisons, 59
matching fiscal periods and 55 also with a single
registrant on each side.** Six annual comparisons meet
both section tests. Keep the [separate existing quarterly
pair](us-periodic-other-issuers-results-20261228.md)
outside these numbers. The May Pioneer mapping remains
excluded. This is a coverage check without investment
outcomes or text scores.

## Original receipts

The [staged plan](us-periodic-other-originals-plan-20261228.md)
used a disjoint queue on the quantitative computer. The
public [EDGAR client](https://www.sec.gov/about/developer-resources)
captured the two PNC quarterlies first, then two Tesla
annuals. The third stage verified 64 originals across 17
annual and 15 quarterly issuer groups. The final stage
added 58 more quarterlies.

The 122 attempts produced 122 distinct receipts and
508,593,811 original body bytes. The first and last
were observed at 06:26:36 and 06:35:06 UTC on December 28.
No retry, redirect, active cooldown, extra service or
change to the scheduled collection. These times cannot
prove availability in 2024. Each receipt is tied to the
source submission, accession, original URL, saved version
and the public acceptance timestamp.

| New groups | Originals | Pairs | Fiscal match | Also sole registrant | Linked MD&A | Linked risk | Both linked |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Annual | 34 | 17 | 17 | 16 | 6 | 8 | 6 |
| Quarterly | 88 | 44 | 42 | 39 | 9 | 0 | 0 |
| Total | 122 | 61 | 59 | 55 | 15 | 8 | 6 |

Use the same [pair logic](../../scripts/report_sec_periodic_reused_pairs.py)
for every row. A linked result requires the fiscal and
issuer checks, sufficient section length and both
boundary links on both originals. Twenty-five pairs
have two long sections in both years, including nine
quarterlies. The difference warrants a separate review
of boundaries and references. Eight originals include
multiple registrants. Keep their identities separate.

Two comparisons need explicit fiscal checks. The 2024
and 2023 June 10-Qs for Electronic Arts show different
year steps from the matching quarterly designations.
The earlier December 2022 observation in another pair
has missing usable fiscal fields under the original rule.
No substitution. Preserve the 2024 filing roster and the
nine first-possible months that it spans.

## Reproduction

On Windows in Conda deepstock run [the offline verifier](../../scripts/capture_sec_periodic_other_issuers.py)
with `python -B -m scripts.capture_sec_periodic_other_issuers --stage 4 --save`.
Stages 1, 2 and 3 replay the corresponding prefixes. No
command-line option submits a request.

| Queue or cumulative receipts | SHA-256 |
| --- | --- |
| Queue | `f3c9e75b2a183c51dd60f9c5be6648ef07794296e3445942a688a755f0136d38` |
| 2 | `82fc6b0e36fcb2dbef3606928644b8473dc8a9b4bdb349fcfb70eecbad1e7b5e` |
| 4 | `6606515c3869d3d50d417bbee4d9521ea39d0e1ddfc09e5b193ebdbf1f8fb367` |
| 64 | `5ce39913caa2eb5bde5037fa0fd214ba80214e28e2e662ce24c65f35e7601355` |
| 122 | `49a481c553deb1e820387748b8470fcf967ab0c721e4c84cd092b52a9dbcdd5b` |
