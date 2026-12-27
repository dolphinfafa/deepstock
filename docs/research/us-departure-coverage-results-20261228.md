# 2024 management disclosures and joined headings

December 28, 2026 in China. The [spacing diagnostic](us-departure-coverage-plan-20261228.md)
produced nine additional full-section matches on the same 117
filings. Keep the [original 60](us-departure-source-results-20261228.md)
as the baseline. None of their normalized matches was lost.
Even among those 60 filings, **55** supporting passages could
not be found in the original SEC body. A section boundary check
alone cannot establish the quality of cited passages.

## Section comparison

In a temporary copy insert one space between an English item
number with two decimal places and an immediately adjoining
letter. Preserve every normalized body. There were 19 insertions
in 11 filings across all item numbers. Of the 20 original
section failures, 19 pass the relaxed 5.02 heading search and
one passes the literal search. Neither search requires all the
placement and length conditions of the original extractor.

| Original against SEC | Same after spacing | Different after spacing | Still absent | Original total |
| --- | ---: | ---: | ---: | ---: |
| Same | 60 | 0 | 0 | 60 |
| Different | 3 | 34 | 0 | 37 |
| Absent | 6 | 1 | 13 | 20 |
| Total | 69 | 35 | 13 | 117 |

All three previously extractable sections that changed in
normalized form matched after spacing. Among seven new sections,
six matched. Count 104 extractable sections separately from
69 whole-section equalities. The normalization removes punctuation.
It does not establish semantic equivalence. The diagnostic applies
to provider copies. It supplies no revised SEC rule.

## Passage locations under the untouched rule

| Section comparison | Filings with citations | All passages located | Passages inside SEC 5.02 | Elsewhere only | Unverified |
| --- | ---: | ---: | ---: | ---: | ---: |
| Equal | 56 | 21 | 61 | 9 | 55 |
| Different | 34 | 21 | 37 | 2 | 20 |
| Absent | 19 | 7 | 27 | 1 | 16 |
| Total | 109 | 49 | 125 | 12 | 91 |

The first two numeric columns count filings. The last three count
whole passages deduplicated within a filing. Among 22 filings
with no match, 33 passages could not be located. A further 38
filings have a mixture including 58 unlocated passages. Eight have
no matching classification. Do not infer factual errors from an
unlocated passage.

## What the provider tags contain

On the licensed host the two departure categories occur on 33
different filings with no overlap. Of those, 22 also have an
executive compensation change, 13 a CFO appointment, four a
CEO appointment, five a director departure and three an officer
departure label. These sets can overlap. Seven provider bodies
and six originally extracted sections have direct grammar linking
an executive role to a departure under the existing diagnostic.

| Supporting text with this tag | CEO departure | CFO departure |
| --- | ---: | ---: |
| Rows | 12 | 21 |
| Mentions corresponding role | 11 | 21 |
| Has a departure trigger | 8 | 16 |
| Both, anywhere | 7 | 16 |
| Direct grammar for an executive role | 0 | 7 |
| Mentions appointment | 0 | 2 |
| Entire passage found in provider section | 7 | 15 |
| Elsewhere only in provider body | 3 | 4 |
| Not located in provider body | 2 | 2 |

The last three rows refer to the provider only. The grammar
measure allows either of the two roles. A trigger can occur
in a denial or a hypothetical. A match does not identify an
individual or an unexpected exit. Neither the SEC context labels
nor provider category rows crossed hosts. No inference about
sensitivity, precision or trading value is justified.

## Reproduction

From Conda deepstock run [heading diagnostics](../../scripts/report_us_departure_headings.py)
on the original server. Pass only the ordered public keys and
section length and hash receipts for the [local comparison](../../scripts/report_us_departure_alignment.py)
on the quantitative host. Both commands read existing files only
and save private evidence. No additional provider query.

```bash
python -B -m scripts.report_us_departure_headings --save
python -B -m scripts.report_us_departure_alignment --save
```

| Output | SHA-256 |
| --- | --- |
| Server analysis | `d1b44adb071609d7133affda9137f1e4fbd7f280e09000e79311f5c36f047317` |
| Transfer | `d79ed349a00bb1a04511d5fc31d840a503883af8b6757a15ee8bbc1e9fd713cf` |
| SEC comparison | `6606bc17f831155c1a6f74b73d3964649dc5f3a52978f4ca46405d3fff449f57` |

Keep H2 closed, the pilot independent and the 2025-26 archive
sealed. The comparison does not change any strategy input.
