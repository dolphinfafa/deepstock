# US issuer documents, public clocks and existing feed, December 25, 2026

**Keep SEC originals and their attachments.** Use ordinary Massive news
for discovery, then check the issuer and the original release. Keep a
separate clock for each version and the first actual retrieval. The
present evidence supports this workflow on existing resources. No new
service or trial was activated.

This is a feasibility audit. The [two failed SEC Stage 1 evaluations](sec-m3-development-20261224.md)
remain unchanged. Two of four evaluations have been used. No strategy
selection, performance trial, subscription, external inference, order or
2025-2026 holdout examination followed.

## Sample and authority

The [selection and additional review rules](us-source-plan-20261225.md)
fix 50 events per 2024 decision quarter, 200 original 8-K results items
for 174 CIKs. Native verification reproduced every accession and decision
date. The quantitative host retained 200 SEC primary documents and 263
linked exhibits with HTTP 200, time and hash evidence. 198 events have
a selected text exhibit. Two had no linked exhibit in this capture. The
sample includes conference and operational updates, such as the
[July 2 Tesla delivery announcement](https://ir.tesla.com/press-release/tesla-vehicle-production-deliveries-and-date-financial-results-webcast-second-quarter-2024). It does not
consist exclusively of earnings announcements.

The [filing flags](us-filing-markers-20261225.csv) compare the same
simple expression on normalized SEC text for source coverage only.
All 200 primary filings contain an Item 2.02 heading. The fixed guidance
phrase appeared in zero primary documents and 27 of the 198 selected
exhibits. This rule identifies phrasing, without resolving direction,
period or truth. Only 32 documents were read under the guidance protocol.

## What the Massive 8-K endpoints add

The [item text](https://massive.com/docs/rest/stocks/filings/8-k-text)
and [disclosure categories](https://massive.com/docs/rest/stocks/filings/8-k-disclosures?assetClass=stocks&license=personal&name=stocks_advanced)
are documented as daily beta products with free early access and
potential changes in availability. They can help reconcile a historical
index. Neither response establishes an EDGAR acceptance or a historical
delivery time. Keep the primary document, its attachments and their
distinct evidence clocks.

The server made 174 requests per endpoint, one bounded date interval
per CIK. All 348 responses were complete without a further page. The
raw intervals included 299 text and 216 category rows.
Only the same CIK, accession number and filing date qualify. Ignore
other filings from the same interval. Keep all category rows for a
matched filing, then count each accession only once per category.

| Measure | Events out of 200 |
| --- | ---: |
| Nonempty filing text | 200 |
| Item 2.02 with the original word boundary | 190 |
| Item 2.02 also allowing a word joined to the item number | 198 |
| Any classification | 71 |
| More than one classification | 15 |
| Financial results | 40 |
| Earnings and performance | 33 |
| Quarterly earnings | 27 |
| Guidance and outlook | 9 |

There are 96 classification rows for the selected filings. Categories
can overlap. By decision quarter, 18, 21, 16 and 16 of 50 accessions
have any classification. The separate joined-word check describes a
formatting difference. It did not change the preregistered phrase test.

Two filings illustrate the remaining heading misses. The
[Humana original](https://www.sec.gov/Archives/edgar/data/49071/000004907124000005/hum-20240118.htm)
has adjacent 2.02 and 7.01 headings. Its extracted text preserves the
7.01 heading. The [Labcorp original](https://www.sec.gov/Archives/edgar/data/920148/000092014824000115/lh-20241024.htm)
lists 2.02 and 9.01. The extracted text preserves 9.01. The
[Labcorp release](https://www.sec.gov/Archives/edgar/data/920148/000092014824000115/form8-kerex991for3q24.htm)
leaves the revenue growth midpoint unchanged while reducing the adjusted
EPS midpoint. Neither the absence of a heading in a derived field nor
a missing category can establish the absence of the event.

The fixed guidance phrase appeared in none of the provider primary texts.
Only one accession has both an outlook category and an exhibit phrase.
Of the 32 separately read events, 16 have any category and four have
an outlook category. Two of the 16 revisions or confirmations in the reading
have that category. The category can describe a forecast with no
demonstrated change. These checks test the usefulness of the two fields
for triage, without labeling provider omissions as mistakes.

## Ordinary news on the existing account

Use the [permission checks](massive-access-20261225.md) independently of
the coverage test. Each request covers one ticker window. Three issuers
required two contemporaneous share-class queries.
All 203 responses arrived without a next page. The window runs from seven
New York calendar days before the filing date through the following day,
capped at the end of development.

| Coverage by decision quarter | Q1 | Q2 | Q3 | Q4 | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Events | 50 | 50 | 50 | 50 | 200 |
| Any ticker article | 50 | 50 | 30 | 31 | 161 |
| Any GlobeNewswire entry | 11 | 8 | 11 | 16 | 46 |
| Verified issuer release | 8 | 7 | 0 | 0 | 15 |
| Event and article pairs | 1,109 | 722 | 251 | 140 | 2,222 |
| Pairs with an insights marker | 0 | 0 | 200 | 140 | 340 |

The 2,222 pairs contain 2,061 distinct article IDs and the same number
of distinct URLs. Across repeated IDs the retained fields agreed. One
article can mention several companies. The 39 empty events stay in the
denominator. Provider coverage and the mix of publishers changed enough
to make a missing news or sentiment observation ambiguous. Massive
[describes the history and hourly collection process](https://massive.com/knowledge-base/article/how-far-back-does-massives-news-and-sentiment-data-go).
The first supported insights date is July 2, 2024. Historical publication
metadata cannot establish delivery by a particular decision time.

GlobeNewswire was the only direct wire publisher in these responses.
Inspect all 87 returned wire entries against issuer, release content,
fiscal period, language and release date. Keep one English source per
matched event, excluding repeats, translations, conference invitations,
other companies and unrelated notices. The other seven publishers
were treated as context. This conservative count can miss indirect copies.
A Benzinga byline in the ordinary feed confers no access to its separate
structured datasets.

All [15 identified releases](us-news-releases-20261225.csv) agree with
their original wire pages to the displayed minute. Eight precede SEC
acceptance, six fall in the same minute and one follows. **Zero changed
the eligible session** under the fixed rule. In particular the second
half yielded no verified issuer matches despite 54 wire entries. There is
no evidence here of complete or stable issuer coverage.

## Independent public clock check

The [37 issuer and publisher links](us-issuer-clocks-20261225.csv) are
a targeted subset of the same 200. Combine the 32 guidance cases and
the seven pre-16:00 acceptances with a later decision day. Two appear
in both sets. Five also appear among the 15 provider matches. Their
clocks agree. Never add the two match counts as independent events.
There are 17 original wire pages, 18 syndicated sources, one date-only
record and one meeting announcement with no verified disclosure time.

29 clocks precede acceptance, four follow, two display the same minute
and two are unknown. Apply the original 30-minute allowance and a strict
09:00 New York cutoff, leaving the historical SEC decisions unchanged.
32 sessions stay the same, two are unknown and the three below could
move earlier **if** the already public material had actually arrived
in time. A release timestamp is neither a first-receipt measurement nor
proof of an executable opportunity.

| Source | Public ET | SEC acceptance ET | Recorded session | Hypothetical session |
| --- | --- | --- | --- | --- |
| [Steel Dynamics](https://www.prnewswire.com/news-releases/steel-dynamics-reports-first-quarter-2024-results-302125101.html) | Apr 23 16:30 | Apr 24 12:37:56 | Apr 25 | Apr 24 |
| [Lowe's](https://www.prnewswire.com/news-releases/lowes-reports-second-quarter-2024-sales-and-earnings-results-302225774.html) | Aug 20 06:00 | Aug 20 08:45:21 | Aug 21 | Aug 20 |
| [Pool](https://www.globenewswire.com/news-release/2024/07/25/2918698/10055/en/Pool-Corporation-Reports-Second-Quarter-Results.html) | Jul 25 07:00 | Jul 25 09:43:03 | Jul 26 | Jul 25 |

The 08:30 examples reach the cutoff exactly and fail the strict test.
A [scheduled conference](https://pnc.mediaroom.com/2024-10-25-PNC-Executives-to-Speak-at-BancAnalysts-Association-of-Boston-Conference) and a
[date-only release](https://investor.zimmerbiomet.com/news-and-events/news/2024/02-08-2024-113055637) remain unknown. The targeted search
was designed to expose timing differences. The three cases do not
estimate the prevalence of earlier releases across the full sample.

## Guidance extraction

The [frozen definition and phrase rule](us-guidance-plan-20261225.md)
cover an explicit comparison to earlier issuer guidance. The
[assisted readings and evidence locations](us-guidance-reading-20261225.csv)
retain seven upward changes, one cut, one narrower range, three maintained
outlooks and four mixed cases. Eleven forecasts have no demonstrated prior
comparison, three lack a qualifying forecast and two remain ambiguous.

| Agreement on revision or confirmation | Cases |
| --- | ---: |
| Both textual reading and phrase | 7 |
| Reading only | 9 |
| Phrase only | 0 |
| Neither | 14 |
| Ambiguous, excluded from the comparison | 2 |

The reading can inspect tables and other linked material. The fixed
expression operates only on the selected exhibit. This is a descriptive
comparison of two workflows on the same evidence. It supplies no
independent accuracy estimate, historical model test or investment signal.
No outside language model or embedding API was invoked.

- [Tractor Supply](https://www.sec.gov/Archives/edgar/data/916365/000091636524000083/ex991-q22024earningsrelease.htm) illustrates a range whose lower bound rose
  as the upper bound fell. [Lowe's](https://www.sec.gov/Archives/edgar/data/60667/000006066724000137/exhibit991-08022024.htm) shows a decline in earlier
  versus updated ranges. A generic reference to updating an outlook
  cannot distinguish the two.
- [Edwards Lifesciences](https://www.sec.gov/Archives/edgar/data/1099800/000109980024000069/ex-991q22024.htm) moved two business metrics in different
  directions. Preserve each metric and avoid forcing a single direction.
- [Wells Fargo](https://www.sec.gov/Archives/edgar/data/72971/000007297124000004/ex993-wellsfargo4q23pres.htm) requires supplemental presentation page 18.
  A comparison with the prior year alone cannot establish a revision.
  [Home Depot](https://www.sec.gov/Archives/edgar/data/354950/000035495024000227/hd_exhibit991x10272024.htm) lacks the needed prior forecast in that exhibit.
- Each stored excerpt fingerprint covers the normalized UTF-8 text from
  at most 96 characters before its recorded offset through 384 characters
  after it, bounded by the document.

The [same-period filing check](us-periodic-coverage-20261225.md)
matched 183 original 10-Q or 10-K reports. At most 40 of the 200
events met the original clock under the processing allowance. Only four
of the 32 guidance cases did. Preserve the release and use the periodic
filing for subsequent verification when its receipt is known.

## Consensus and call materials

A case-insensitive literal search for the word consensus in historical
ordinary-news headlines and descriptions found 79 event-article pairs,
72 distinct IDs and 47 of 200 events. Within the 32 guidance cases,
eight events have a mention. Six pairs across three events precede
both the public minute and SEC acceptance. Six pairs concern the same
minute or later and one lacks a public clock. Some mentions summarize
multiple stocks. One of the three early events concerns vehicle deliveries.
These results do not establish a consistently defined, time-versioned
EPS or revenue expectation with a pre-release receipt. No surprise series
was created.

The [32 call checks](us-call-materials-20261225.csv) link the original
announcement and a public issuer or distribution location. They record
advertised meeting times in New York. The Tesla event only schedules a
separate later results call. Among the other 31, 19 yielded a schedule,
release or webcast without a verified transcript in this search. Two
provided [management commentary](https://s2.q4cdn.com/462548525/files/doc_financials/quarterly/2024/q1/Q1-2024-DVN-Q-A-Webcast-Commentary-Transcript.pdf) or
[prepared remarks](https://s21.q4cdn.com/968238644/files/doc_financials/2024/q1/Transcript-As-Prepared-for-Posting_1Q2024-FMC-Earnings.pdf). Ten have identifiable questions
and answers. Eight were directly readable and two were confirmed from
indexed issuer-hosted pages, [Hologic](https://s29.q4cdn.com/816090369/files/doc_financials/2024/q1/HOLX-USQ_1Q24-Transcript_2024-02-01-FINAL.pdf) and
[T. Rowe Price](https://investors.troweprice.com/static-files/86f0f1e1-3ee5-4adb-9dc3-fe31deec2e15). Multiple versions can circulate.
Some transcripts are edited third-party products linked by issuers.
The table stores links and page references only. It does not establish
reuse rights or permanent free access.

Even granting immediate processing of a call at its **scheduled start**
plus the standard 30 minutes, 15 of 31 are too late for the recorded
decision. For the ten with questions, four fail at the start. The
[T. Rowe Price schedule](https://investors.troweprice.com/events/event-details/q3-2024-trow-earnings) places the end at
08:45, ruling out a fifth complete call under that schedule. The other
five are only possibilities. None has a verified historical receipt.
The [Lowe's questions](https://corporate.lowes.com/sites/lowes-corp/files/q2-2024-earnings-call-transcript-final.pdf) would also be too late for
the earlier decision suggested by its 06:00 press release. Never join
a later answer to an earlier announcement using the issuer and day alone.

## Next action and reproduction

Keep one record per accession, document type and version, including
publication, SEC acceptance, first local receipt, source timezone and
text hash. Resolve duplicates across share classes and public copies.
For a new receipt, retain both the old and revised text. Use only the
version actually available by the cutoff. Public pages can establish
where to look for a statement. Any automated collection beyond present
permissions needs a separate check of access and reuse rights.

1. Use the original filing and linked release as the evidence base. Read
   numerical tables and preserve old and new ranges, unit, metric, scope
   and evidence location. Keep mixed and unknown cases explicit.
2. Use issuer pages or wires for a second clock where timing matters.
   Require prospective arrival evidence before changing a historical
   assumption. Do not modify the existing shadow collector in this check.
3. Leave transcript and consensus features outside the decision inputs.
   Reassess data purchases only if an independently reviewed strategy
   requires a defined field with proven incremental value.

Run in the existing deepstock conda environment with no network access.
The [SEC verifier](../../scripts/report_sec_source_pilot.py) reads the
public tables by default. On the quantitative host run
`python -B -m scripts.report_sec_source_pilot --archive artifacts/research/sec-news-20261225`
to verify the selected records and primary and exhibit receipts. On the
existing feed host run
`python -B -m scripts.report_sec_partner_coverage --root artifacts/research/resource-audit-20261225`
for the [offline comparison](../../scripts/report_sec_partner_coverage.py).
The latter checks complete private receipt sets and the retained fields.
Neither script requests data or emits licensed article text.

The two companion receipt sets are independent of the 68 access checks.

| Complete response set | Requests | SHA-256 of ordered receipt names and content hashes |
| --- | ---: | --- |
| News | 203 | `12f473a66d7c49c1e0265be6f8e19644b7ff1d5f1923e37adcfb3a3ce065c204` |
| Filing text and classification | 348 | `518a5ac72d85820e8fb2ca07efb53379a958922acbf9bb0b5ae36860e4e28d4f` |
