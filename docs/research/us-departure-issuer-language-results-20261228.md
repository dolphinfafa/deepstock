# Executive wording in the original 2024 Item 5.02 filings and attachments

December 28, 2026 in China. **Five** of the 117 retained
filings have explicit exit grammar for the same office in
the original Item 5.02 and a visible Exhibit 99. Only one
also has the same full name under the existing strict
grammar. All five refer to the financial officer. This is
a literal comparison, not a count of verified departures.
Two of the five also contain language from the planning
or retirement list in the exhibit. Keep the H2 result,
failure and event definition unchanged.

## Paired records

Under the [fixed language check](us-departure-issuer-language-plan-20261228.md),
reproduce all original 2024 observations and the
[67 original attachments](us-departure-exhibit-receipts-20261228.md).
Three filings have two eligible documents each, 61 have
one and 53 have none. Never join a role from one attachment
to a verb in another. Retain all 117. Apply the earlier
[direct phrase grammar](../../scripts/report_sec_role_links.py)
to each source. All original sections include a role,
a departure word and a marker under the historical rule.
Only ten contain a direct role and exit phrase. Five have
a literal full name attached by the existing grammar.

| Item 5.02 wording | No attachment | No direct phrase in attachment | Direct phrase in attachment only | Direct for same office | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct | 1 | 4 | 0 | 5 | 10 |
| No direct phrase | 52 | 54 | 1 | 0 | 107 |
| Total | 53 | 58 | 1 | 5 | 117 |

A phrase that does not match this narrow grammar is not
a negative event. Names remain on the collection host.
Compare only the entire normalized name and the same
office within each original filing. These patterns miss
titles, alternate phrasing and qualifications. They can
also capture hypothetical or unrelated departures.

| Visible language | Documents of 67 | Release-labelled subset of 59 | Filings of 117 |
| --- | ---: | ---: | ---: |
| CEO or CFO | 66 | 58 | 64 |
| Departure term | 25 | 21 | 23 |
| Both in one attachment | 24 | 20 | 23 |
| Explicit role and exit | 6 | 6 | 6 |
| Full name in explicit phrase | 2 | 2 | 2 |
| Appointment | 37 | 33 | 35 |
| Appointment without explicit exit in that attachment | 34 | 30 | 32 |
| Planning or retirement marker | 17 | 14 | 17 |
| Board departure grammar | 3 | 1 | 3 |

The original text reader and a separate visible block
rendering differ in normalized content for 51 documents.
One of the 67 has a different appointment result. None
has a changed direct exit phrase flag. Counts in the
table use the visible rendering. No attempt is made to
attribute truth to a particular later reader.

Among 67 first 1,000-character regions, 35 include several
different explicit days and five contain none. Of the 27
with a single day, 22 coincide with the New York acceptance
date and five precede it. Two show time and zone language,
both on attachments lacking a direct officer exit phrase.
A date or clock can refer to an activity or conference
call. No publication time is inferred.

## Reproduce on the collection host

In Conda deepstock, offline, retain the original native
text checks and store only the local evidence. No new
subscription, label decision, pilot linkage, threshold,
outcome, order or return.

```bash
python -B -m scripts.report_us_h2_exhibit_language --save
```

Evidence SHA-256
`65cf1711d13e9cafd062d0028f5393143ea0def9a192b4348001757fe4725fad`.
