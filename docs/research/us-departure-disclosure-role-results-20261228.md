# Office-specific support for management departure categories

December 28, 2026 in China. **Seven of 33** filings
with the existing provider's CEO or CFO departure
classification also have the original explicit role
and departure grammar in a complete citation located in
Item 5.02. All seven concern the CFO. Three more SEC
sections meet that grammar without the corresponding
classification. Treat the [existing disclosure service](https://massive.com/docs/rest/stocks/filings/8-k-disclosures)
as a way to find material for review. Precision and
recall require independent event labels.

## Which part of the citation holds up

The [predefined comparison](us-departure-disclosure-role-plan-20261228.md)
keeps 117 filings. Eight have no disclosure row and 76
have other categories only. The remaining 33 filings each
have one relevant category and no overlap between the two
offices. The archive has 230 total classifications, with
127 complete citations matched to the SEC section, 12 to
the body only and 91 unverified. Retain the earlier
[228 distinct passages](us-departure-source-results-20261228.md)
and both duplicate uses. Neither an omission marker nor
a partial match qualifies as a complete citation.

| Same category and its own supporting text | CEO | CFO | Total |
| --- | ---: | ---: | ---: |
| Classified as a departure | 12 | 21 | 33 |
| Complete passage in SEC Item 5.02 | 10 | 19 | 29 |
| Complete passage only elsewhere in the filing | 0 | 0 | 0 |
| Complete passage unverified | 2 | 2 | 4 |
| Located in section and mentions the same office | 9 | 19 | 28 |
| Located and mentions office and departure | 6 | 14 | 20 |
| Located and both in a punctuation span | 5 | 12 | 17 |
| Located and both in a span after joining lines | 5 | 12 | 17 |
| Located and explicit grammar for this office | 0 | 7 | 7 |

First match the **whole normalized citation** to the
original SEC Item 5.02 using the accession-bound digest.
Then measure grammar in the original provider citation,
retaining its punctuation. The full-section test below
is a separate observation. The same phrase could occur
more than once. Normalization can remove boundaries.
The table does not claim exact character offsets or
prove that the cited wording is about the filer.

## Independent checks on the same filings

Of the 21 CFO departure categories, seven have the
same direct grammar somewhere in the full SEC section.
All seven also pass the located citation test. Four of
the 21 have direct CFO wording in an Exhibit 99. Three
pass the located direct, original direct and attachment
direct checks together. No comparable direct wording
occurs on the CEO side. These are documents from the
same issuer. Agreement cannot establish source independence.

Of the 33, 21 have earlier tagged news. Two have earlier
news with the same office and a departure in one span.
Both are CEO references and still have the [literal
limitations](us-departure-literal-results-20261228.md).
Two filings have a repeated earlier title in a visible
exhibit. Preserve the original clock uncertainty and
all missing channels. H2 remains closed. No new label,
selection, funding decision, historical outcome, paid
service, trial, operating feed change or order.

## Reproduction

Use the original [SEC passage verifier](../../scripts/report_us_departure_passages.py)
on the quantitative computer. Verify the public receipt
`4ba373722e7ce3b76b0c883a7643e4418f2f62dad3650a50c09a032c6637eb27`
for the existing 117 public keys and 228 references.
Reopen the earlier literal findings on the server together
with the local provider disclosures. The [offline join](../../scripts/report_us_h2_disclosure_roles.py)
uses Conda deepstock. Keep every row and taxonomy local.

```bash
python -B -m scripts.report_us_h2_disclosure_roles --save
```

Evidence SHA-256
`3413649254eb10688d4656341a4367bef78116f75f5cd024bfb86663f754720a`.
