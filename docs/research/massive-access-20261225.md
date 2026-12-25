# Massive account evidence, December 25, 2026

Use the existing stock feed for secondary discovery and targeted checks.
Retain the SEC accession, primary filing, exhibits, acceptance and observed
delivery clocks. There is no measured need to buy a new feed for this step.

## What worked

The [request ledger](massive-access-20261225.csv) covers 68 authenticated,
read-only GET requests on the development host between 08:10:25 and
08:25:42 UTC. Exactly 51 returned data and 17 returned HTTP 403.
Some requests exercise the same endpoint with different filters.
Every path is relative to `https://api.massive.com`. The counts describe
this credential, request scope and observation date. Subscription name,
billing, redistribution, real-time status, flat-file and WebSocket access,
full history and contractual rate limits remain unverified. No purchase,
trial activation, order, account change or external inference took place.

| Need | Direct observation | Research decision |
| --- | --- | --- |
| SEC filings | Index, 8-K item text, disclosure labels with supporting text, 10-K sections, risk factors, 13F and Forms 3 and 4 returned rows. Three issuer/date checks returned matching CIKs in the requested 2024 intervals. | Test item and accession concordance first. The observed date fields cannot supply an acceptance or a receipt clock. Read the release exhibit separately. |
| Insider data | Transactions and holdings returned rows. | An insider transaction can precede its filing. Aggregated or last-filed fields cannot establish what was known on the transaction date. |
| Ticker news | Early 2024 sample had publication time, ticker, title, publisher and URL. November 2024 sample also carried insights. | Check the [fixed 200 events](us-source-plan-20261225.md) for duplicates, attributable releases and time sensitivity. No reconstruction of pre-coverage sentiment. |
| Price history | AAPL ascending daily 2015-01-02 to 2024-12-31 returned 758 bars from 2021-12-27. Minute 2021-12-20 to 2022-01-07 returned 8,075 bars from 2021-12-27. A 2024 minute, a session summary and a stock snapshot also worked. | Preserve the licensed price archive. Both range probes were clipped. A successful query can still miss the early part. No inference about other symbols or a permanent earliest date. |
| Reference and corporate actions | Dated ticker detail, inactive securities, IPOs, related tickers, symbol changes, float, dividends, splits, short interest and short volume responded. | Use dated records to check identities and actions. Current classifications cannot be backfilled as historical membership. |
| Other markets | An options contract directory, EURUSD and BTCUSD daily samples, Treasury yields and inflation expectations responded. | Directory access provides no evidence of quote access. The macro series need vintage and release checks before historical use. |

The provider describes its [ticker news archive and delivery](https://massive.com/knowledge-base/article/how-far-back-does-massives-news-and-sentiment-data-go).
Coverage is thin before late April 2021, insights began on July 2, 2024
and hourly updates can lag publication by several hours. A historical
`published_utc` is a publisher timestamp. Store first receipt separately
for forward observation. An empty early search has little diagnostic value.

## Explicit denials

| Family | HTTP 403 observations | Scope |
| --- | ---: | --- |
| Benzinga | 8 | Earnings, guidance, calls, transcripts, live transcripts, ratings, analyst insights and news |
| Stock financials v1 | 4 | Income, balance sheet, cash flow and ratios |
| Tick-level stock data | 2 | AAPL trade and quote requests for June 3, 2024 |
| Index bars | 2 | SPX and VIX daily requests for December 30, 2024 |
| Options | 1 | AAPL options snapshot |

Do not assume broad access from the [stock API catalog](https://massive.com/docs/rest/stocks/overview).
The existing ordinary news feed did not establish versioned analyst
consensus, historical calls or a pre-release expectations series. Preserve
missing values. Neither an issuer outlook nor a later article describing
a beat is safe to substitute for pre-release expectations. The denied
[earnings](https://massive.com/docs/rest/partners/benzinga/earnings) and
[guidance](https://massive.com/docs/rest/partners/benzinga/corporate-guidance)
products remain outside this scope. An issuer-hosted release and the public
EDGAR exhibit are the first sources to inspect for forward guidance.

## Limits of the credential audit

The project's environment files on the three active work hosts showed a
Massive REST credential only on the development server. No separate
Massive or Polygon flat-file credentials appeared in those files.
[Bulk downloads](https://massive.com/docs/flat-files/quickstart)
require a distinct S3 access key and secret. The
[subscription page](https://massive.com/dashboard/subscriptions)
required an account login. No authenticated dashboard was available.
No credentials were requested, entered or transferred between devices.

A snapshot cannot establish the [exchange agreements or feed delay](https://massive.com/knowledge-base/article/how-quickly-can-i-access-massives-market-date).
Opening another socket could use a [limited connection slot](https://massive.com/knowledge-base/article/why-do-massive-websocket-disconnects-happen).
No socket or bulk-download test was needed for the offline study.
A [denied request](https://massive.com/knowledge-base/article/why-am-i-not-authorized-when-attempting-to-connect-to-massives-websockets)
can reflect the product, historical window or specific data requested.
The provider [retired its legacy financial statements route](https://massive.com/knowledge-base/article/what-fields-can-i-expect-from-massives-financials-api).
Do not use that route as a fallback for the four denied v1 requests.

## Earliest observed values in ascending requests

| Filter | Field | First observed value |
| --- | --- | --- |
| Filing index and 13F | filing date | 1980-01-02 |
| [8-K item text](https://massive.com/docs/rest/stocks/filings/8-k-text) | filing date | 1999-11-05 |
| [10-K sections](https://massive.com/docs/rest/stocks/filings/10-k-sections) | period end | 2000-12-31, filed 2001-03-16 |
| 8-K disclosure classification | filing date | 2020-01-02 |
| Risk factors | filing date | 2015-01-02 |
| Form 3 and Form 4 | filing date | 2003-07-28 and 2003-09-30 respectively |
| Insider activity | transaction date | 2003-09-10, last filing 2004-02-13 |
| Insider holdings | last filing date | 2003-07-28 |
| Ordinary news, all and AAPL | publication day | 2016-06-22 and 2017-04-10 respectively |
| AAPL short interest and short volume | settlement date and date | 2017-12-29 and 2024-02-06 respectively |
| AAPL dividend and split | ex-date and execution date | 2012-08-09 and 1987-06-16 respectively |
| Treasury yields and inflation expectations | observation date | 1962-01-02 and 1982-01-01 respectively |

These are sorted sample responses. They do not validate intervening history,
version availability or the earliest coverage for each security. In
particular the filing index and the corresponding text/classification have
different observed time spans.

## Receipt verification

The credential stayed on its host in an authorization header. Redirects
were disabled. The ledger contains parameters, response metadata, field
names and observed dates only. Each batch used one request at a time,
with 13 seconds between requests. `has_next` describes pagination reported
by the provider. `info` is a presence check for selected keys. An empty
list there has no general meaning for the schema.

Each row recovers the private audit line by removing `batch`, expanding
the JSON object `observations`, parsing `params`, `count`, `http` and
`has_next` as JSON and using the standard Python JSON serializer with
sorted keys and a terminal LF. Rebuilding each file from the shared CSV
reproduced the original SHA-256 values. The [offline test](../../tests/test_massive_access_ledger.py)
checks each batch and the reported permission counts without using a key.

| Batch | Requests | SHA-256 |
| --- | ---: | --- |
| acct01 | 17 | `e1f165ab099fb0f6f60cd042d45f327f82418059246655734fc8f74a78468d40` |
| acct02 | 26 | `ea54ad0c82c61379ca746ec2174e254eee4472c39d6ddf5ca1cdbbc95f5eba1f` |
| acct03 | 25 | `19a95ae3f31b6dd06797b27cc1a84631495169c6ceabcd2a1fd8219ea2622023` |
