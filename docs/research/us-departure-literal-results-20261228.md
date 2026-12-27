# How far a literal match goes

December 28, 2026 in China. None of the three earlier
[news descriptions](us-departure-news-results-20261228.md)
with both role and departure language shares an office
and departure family **within a punctuation span on both
sides** with the SEC section or a visible exhibit. Keep
the three as leads. A change in wording or a cross-line
reference can evade this check. A matching phrase can
also refer to a different person.

## Primary and attachment evidence

Use the [fixed comparison](us-departure-literal-plan-20261228.md)
for the original 117 filings and all 67 visible attachments.
The first span test treats punctuation and line breaks as
boundaries. The joined view ignores line
breaks. Counts are per document. Two occurrences of the
same departure word can supply distinct tokens.

| Wording | Item 5.02 | Exhibit 99 |
| --- | ---: | ---: |
| All documents | 117 | 67 |
| Both office and departure anywhere | 117 | 24 |
| Both in a span | 25 | 11 |
| Both in a span with a distinct abruptness token | 9 | 2 |
| Both in a span with a shared departure and abruptness token | 3 | 1 |
| Direct grammar anywhere | 10 | 6 |
| Direct grammar within a span | 9 | 6 |
| Direct grammar and a separate marker within a span | 2 | 0 |
| Both in a span in the joined view | 29 | 12 |
| Both with a separate marker in the joined view | 13 | 2 |
| Direct grammar in the joined view | 10 | 6 |

In 30 of 117 sections a departure and an abruptness match
overlap. In 43 a negation occurs near at least one
departure or abruptness word and in 20 a contingency
occurs nearby. The [original prefix checks](../../scripts/report_sec_departure_context.py)
are applied to either kind of token here. They are not
limited to a sole marker. At least one matched span includes a
negation in one of the 25, a contingency in two and board
departure grammar in three. These categories can overlap.
Proximity does not resolve scope.

Among 64 filings with exhibits, 63 have an office in
common, 15 have a departure word family in common and
14 have both in a single corresponding exhibit. Enforce
the same pair within a span in each source and six remain,
or eight after removing line breaks. Four of the five
filings with [direct CFO grammar on both sides](us-departure-issuer-language-results-20261228.md)
have the same pair by both span tests. The fifth uses
resignation and departure in different documents. It
would be misleading to read that difference as evidence
against a departure.

## The news record

Retain 537 filing and article pairs. Each includes a
title and a description slot, including 22 missing
descriptions. Earlier, simultaneous and later publication flags,
other symbol tags, the five [repeated titles](us-departure-news-reuse-results-20261228.md)
and all 35 missing news channels remain unchanged.
Do not combine a title and a description or two exhibits.

All three earlier descriptions use the CEO role. These
are categories inferred by the fixed literal check.
There is no direct grammatical match on either side in
these three filing comparisons.

| Description span containing office and departure | Item 5.02 spans with CEO | Attachment spans with CEO | Caution |
| --- | --- | --- | --- |
| Step down | Departure, termination | Termination only after removing line breaks | Different word family |
| Termination | Resignation, step down | No attachment | Conditional word near the news term |
| None | None | None | Other ticker present |

At document level all three share an office with the
SEC section. Two also share a departure family. Neither
maintains the joint match within a span. The analyst
still needs the actual subject, employer, scope of
conditions, effective date and release time. These
diagnostics cannot verify an event or quantify missed
departures outside this sample.

## Offline replay

Use Conda deepstock. On the quantitative computer run
the [public reader](../../scripts/us_h2_literal_context.py).
Check the receipt before the [licensed server join](../../scripts/report_us_h2_literal_news.py).
The compact public register stores no names, body text
or news IDs. The private join stays on the server.

```bash
python -B -m scripts.us_h2_literal_context --save
python -B -m scripts.report_us_h2_literal_news --save
```

Public SHA-256
`cd2596a5df28be8d8b407dd418d6f0162b3b126ea27e80ed8f5fd5b28655acc9`.
Private SHA-256
`1c70a3b7abb3272b24723e0d2174da953e77999c6a125417c6745a9bb618dd9e`.
No new downloads, purchases, event changes, additional
trials, outcome tests, restricted years or orders.
