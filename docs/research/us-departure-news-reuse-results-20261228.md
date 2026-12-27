# Ordinary news reused in a 2024 filing

December 28, 2026 in China. **Five complete earlier
GlobeNewswire titles** also appear in visible Exhibit 99
text in the corresponding filing. Each is in a different
accession. No complete description passes this check.
Count the repeated wording once when assessing corroboration.
A title match does not establish authorship or delivery time.
None of the three descriptions with role and exit words
occurs on a filing where the primary or the attached
documents meet the original direct grammar.

## How much evidence is present

The [fixed set](us-departure-news-reuse-plan-20261228.md)
keeps all 117 filings, 67 exhibits and 537 filing and
article pairs. Each table below counts distinct filings.
Keep the missing channels and the timestamps as originally
recorded. A news item can discuss another issuer.

| Filing | Tagged article | Symbol without article | No usable symbol | Total |
| --- | ---: | ---: | ---: | ---: |
| Has an Exhibit 99 | 47 | 14 | 3 | 64 |
| No such attachment | 35 | 12 | 6 | 53 |
| Total | 82 | 26 | 9 | 117 |

Apply the [same primary and attachment grammar](us-departure-issuer-language-results-20261228.md).
Five filings match in both sources for the same office,
so the rows involving direct phrases overlap. A timestamp
strictly before the filing's SEC acceptance defines earlier.
No publication time is inferred from printed dates.

| Direct role and exit language | Filings | Any news | Earlier news | Earlier wire | Exact earlier title |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original Item 5.02 | 10 | 7 | 6 | 3 | 1 |
| Visible exhibit | 6 | 4 | 3 | 1 | 0 |
| Same office in both | 5 | 3 | 2 | 1 | 0 |
| Neither source | 106 | 74 | 68 | 19 | 4 |
| All | 117 | 82 | 75 | 22 | 5 |

The three earlier [news descriptions](us-departure-news-results-20261228.md)
with a role and a departure word fall in the fourth row.
No title or description met the direct grammar. This narrow
test may miss valid wording. It does not confirm or exclude
a management event. The direct language in SEC documents
can also refer to planning, contingencies or other people.

## Complete field test

Normalize case and Unicode and keep only letters and digits.
The 537 titles include 509 with at least 32 normalized
characters and 28 shorter ones. The descriptions include 505
at that length, ten shorter ones and 22 empty ones. Check
1,014 fields, or 1,007 distinct checks after deduplication
within each accession. Keep duplicates in the final counts.
Send only the public keys and sorted, unique length and SHA-256 pairs. Neither source
text nor a licensed news identifier changes hosts.

On the quantitative computer, search the normalized
historical Item 5.02 section, original primary document
and each visible attachment separately for complete fields.
No match in a primary text. The five title matches are
all in attachments. Four have a press-release indication
on the corresponding link. None of those five matching
attachments has direct exit language. All five titles are
from the identified wire, tagged without another symbol.
They precede acceptance. Timing cannot distinguish reuse
from distribution of the same document through two channels.
Rewriting, translation or a partial passage will escape
this check. No full article or external inference was used.

## Reproduction

Use Conda deepstock. On the server run the
[question builder](../../scripts/us_h2_news_fields.py),
then verify the restricted public-key digest packet on the
quantitative computer. Run the [archived comparison](../../scripts/us_h2_public_reuse.py)
there and return the public controls and matched digests.
Run the [local join](../../scripts/report_us_h2_news_reuse.py)
on the server. No downloads, orders, outcome labels, trials,
subscription changes, event changes or restricted years.

```bash
python -B -m scripts.us_h2_news_fields --save
python -B -m scripts.us_h2_public_reuse --save
python -B -m scripts.report_us_h2_news_reuse --save
```

| Register | SHA-256 |
| --- | --- |
| Questions | `fc1ef7b6168ea925a76e6675da9ecb4bd6745f181b0ad95f78cf51c6aa42d166` |
| Public matches | `c5233c97deb348c41c0875baf8e1c38a7cd3b5c19dbbe8fff69a39a86f27a60a` |
| Attribution | `6e57af854fb57cdf01af2ec18806591680bc6e76f8ef5bd14c8d4d7368eaac01` |
