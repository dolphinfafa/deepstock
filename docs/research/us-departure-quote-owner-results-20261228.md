# Employer and timing words in the original CFO quotations

December 28, 2026 in China. **Five of the seven direct
CFO classifications use future wording.** One uses past
or perfect tense and one an infinitive. The sole matched
name across a primary and an exhibit also has future
wording. None of this establishes the date on which
any departure took effect.

## Count each original source separately

Use the [earlier quotation evidence](us-departure-quote-names-results-20261228.md)
and [employer wording plan](us-departure-quote-owner-plan-20261228.md).
Recheck all 117 primary filings, 67 existing exhibits,
228 distinct support questions and 230 uses. The 137
unique locations still comprise 125 in the section and
12 elsewhere in the primary. Keep all 91 missing.
Of 33 relevant classifications, 29 have a unique
location. Retain 12 CEO and 21 CFO classifications.

| Original scope | CFO direct | Future | Past or perfect | Infinitive | Company possessive inside | Following company phrase | Effective words | With subsequent date pattern |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Complete primary | 10 | 7 | 2 | 1 | 2 | 2 | 4 | 3 |
| Item 5.02 only | 10 | 7 | 2 | 1 | 2 | 2 | 4 | 3 |
| Unique matched questions | 8 | 6 | 1 | 1 | 2 | 2 | 4 | 3 |
| Direct classified office | 7 | 5 | 1 | 1 | 2 | 2 | 4 | 3 |

These are overlapping views. There is one direct
expression per counted filing or quotation in each.
There are no direct CEO matches in this narrow grammar.
Three primaries have direct CFO syntax without a direct
classification of that office in the verified quotes.
Do not assign the role by proximity or by a missing
citation.

- The modifier is the optional expression inside the
  original office and departure pattern. Preserve a
  company phrase immediately following the office
  separately. An employer name, identity or affiliation
  cannot be inferred. No subsidiary or affiliate marker
  appeared in these seven local spans. All four named
  quotations lack a modifier inside the narrow expression.
  Two have a following company phrase. Three of the
  four name links use future wording.
- Four quoted spans mention succession. One has
  appointment language. None of the seven has a detected
  negative or conditional prefix, a separately detected
  intention marker or a board exit in that span. The
  infinitive alone cannot establish an intention, a
  decision or its completion. Checking the truncated
  edges did not change the recorded warnings.
- Count a date pattern only if it follows an effective
  marker inside the same bounded punctuation segment.
  It may refer to a successor or a separate event. This
  intentionally permissive check can include a date with
  no year. The [next date check](us-departure-expression-date-plan-20261228.md)
  examines attachment and ambiguity. Preserve the
  historical H2 result. No new trial or reassignment.

## Offline verification

On the quantitative computer in Conda deepstock run
[the source reader](../../scripts/us_h2_quote_owner.py)
against the original offset register. The
[server reader](../../scripts/report_us_h2_quote_owner.py)
uses only public filing keys and comparison flags. Both
recheck their prior receipts. No text, locations or names
cross hosts. No model or data purchase, outcome or sealed
sample inspection.

```bash
python -B -m scripts.us_h2_quote_owner --save
python -B -m scripts.report_us_h2_quote_owner --save
```

- Wording SHA-256 `a159ff17a5963ec877ee3c1f493597f64577383a514865f274f6a815ab032e57`.
- Classification check SHA-256 `8452420bf7bc3eb6180aad4ea7149e6707dbc2ab8802ad84b8082d59e17644fb`.
