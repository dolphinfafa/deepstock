# Ordinary news around the retained 2024 management filings

December 28, 2026 in China. **75 of 117** original filings
have at least one earlier news record tagged to a reported
symbol. **Three** have earlier descriptions containing a
CEO or CFO term and a departure word. **Zero** pass the same
direct role and exit grammar used on the [original SEC documents](us-departure-issuer-language-results-20261228.md).
The original Item 5.02 sections give ten direct matches and
the attachments give six, with five overlapping by office.
Use ordinary news for context and provenance. The tested
metadata alone do not verify that an issuer disclosed a
departure or that it was actionable before the filing.

## How much is available

The existing [ordinary news feed](https://massive.com/docs/rest/stocks/news)
returned 539 entries over the [109 fixed requests](us-departure-news-windows-20261228.md)
on the licensed server. Reopen all 791,074 decoded bytes and
verify complete receipts without continuation. Every article
passes the original ticker and clock checks. Keep the 117
filings and exact New York search boundaries from seven
calendar days before filing through the day after filing.
Restore each original interval after transport. Compare the
publisher timestamp with the exact SEC acceptance instant.
Neither publisher nor SEC time establishes delivery to an
investor. The later collection clock is separate.

- 105 filings have a single symbol and three have two.
  Nine have no usable symbol. Of 111 ticker uses, 83 have
  news. Of 117 filings, 82 have news and 26 have a symbol
  with no article. Retain both types of missing evidence.
- There are 530 distinct article IDs and 530 distinct URLs.
  Repeated IDs have identical provider records. The 539
  ticker uses of articles become 537 distinct filing and
  article pairs after deduplicating classes in each filing.
  Seven occurrences are additional uses across filings.
- Of 537 pairs, 135 have no other ticker and 402 have other
  symbols. A lone ticker tag still cannot identify the subject
  of a sentence. 22 pairs lack a description. There are
  eight publisher labels. Require both the publisher name
  and matching host to classify the 51 GlobeNewswire pairs.
  The 486 other pairs include various forms of coverage.
  Their labels alone cannot establish editorial independence.

## Fixed literal checks

A pair can meet several conditions. Distinct filing counts
in the last two columns cannot be added across rows. There
are 419 pairs before acceptance and 118 after, with none
exactly equal. Forty filings have later coverage. A story
appearing for more than one filing keeps each separate clock.

| Condition | Pairs | Earlier pairs | Filings | Filings with earlier pair |
| --- | ---: | ---: | ---: | ---: |
| Any article | 537 | 419 | 82 | 75 |
| No other symbol tag | 135 | 106 | 49 | 45 |
| Identified press wire | 51 | 41 | 23 | 22 |
| Executive role | 29 | 17 | 15 | 12 |
| Appointment | 8 | 3 | 6 | 3 |
| Departure word | 6 | 4 | 6 | 4 |
| Role and departure in one field | 3 | 3 | 3 | 3 |
| Direct role and exit grammar | 0 | 0 | 0 | 0 |

Titles have 12 role matches and one departure match, with
no joint match. Descriptions have 27 and five respectively.
All three joint matches are outside the identified wire.
One also has another symbol tag. Two pairs in the full
population have planning or retirement markers. No fields
or articles were concatenated. No provider sentiment, linked
articles, new data service, trial, event reclassification,
returns, holdout access or change to the failed H2 decision.
[Check for complete repeated fields](us-departure-news-reuse-plan-20261228.md)
before treating the channels as distinct evidence.

## Replay

Use Conda deepstock on the licensed server and keep the
[raw receipts](../../scripts/capture_us_h2_news.py) and
[filing comparisons](../../scripts/report_us_h2_news_coverage.py)
there. Both commands below are offline.

```bash
python -B -m scripts.capture_us_h2_news --save
python -B -m scripts.report_us_h2_news_coverage --save
```

| Register | SHA-256 |
| --- | --- |
| News | `4e4e6a69c6a763cb8fe0d30fd86be4d710488af35aac25aff0142d39c7075b82` |
| Comparisons | `05287fc0c14bbd1d4251b64ff975761074889e42e06d7fd17be202da3acee572` |
