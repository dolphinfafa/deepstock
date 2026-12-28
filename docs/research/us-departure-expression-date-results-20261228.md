# Departure wording supports two explicit future dates

December 28, 2026 in China. Retain the original H2 evaluation
and the [seven direct CFO assignments](us-departure-quote-owner-results-20261228.md).
**Two of seven** place a full date directly after an effective
phrase or an immediately following "on". Both explicit dates
follow both the report date and the filing date. Neither
establishes that the departure occurred. One of the two has
the same date after a same-office departure in Exhibit 99.

## What the dates refer to

The [frozen scope](us-departure-expression-date-plan-20261228.md)
retains 117 filings, 67 previously archived exhibits, 228 quotation
questions and all 230 uses. The original report date precedes
the filing date in 73 filings and is the same in 44. These are
filing-level clocks. Neither is substituted for an effective
date. Keep the original 12 CEO and 21 CFO assignments. The
seven direct assignments are CFO expressions. Five use future
syntax, one uses an infinitive and one uses a past or perfect form.

| In the seven direct expressions | Mentions | On both filing and report dates | After both |
| --- | ---: | ---: | ---: |
| Preceding the expression | 2 | 2 | 0 |
| Immediately after effective wording | 1 | 0 | 1 |
| Immediately after the role and "on" | 1 | 0 | 1 |
| Fiscal reference in a conditional clause | 1 | 0 | 1 |
| Timing bound in a succession clause | 1 | 0 | 1 |

All six mentions give complete calendar dates and none is
ambiguous under the specified parser. Two quotations each
contain two distinct dates. Four quotations contain effective
language. In three, effectiveness depends on the appointment
of a successor. One of those three has no date. The two others
contain the fiscal reference and time bound above. The one
date directly after effective wording is in the infinitive
expression. The one attached after "on" is in future wording.
It is also the sole prior paired name link with a same-date
match in the exhibit. A repeated statement in the same filing
is not independent confirmation.

## Wording coverage

| Original scope | Direct CFO expressions | Explicit date mentions | Dated after effective or role plus "on" |
| --- | ---: | ---: | ---: |
| Item 5.02 | 10 | 9 | 2 |
| Original body | 10 | 9 | 2 |
| Unique quote questions | 8 | 6 | 2 |
| Prior direct assignments | 7 | 6 | 2 |
| Exhibit 99 | 6 | 1 | 1 |

These scopes overlap. One preceding date in the full
section has a different relation to the two filing clocks.
No relation differs in the seven assignments. Three of
the seven quotes omit a segment edge. One past or perfect
expression gains a preceding date in context. Neither
attached date relies on a cut edge. There are no explicit
immediate triggers in these seven.

## Interpretation and verification

The grammar retains a nearby date as evidence only. The
reader does not supply missing years, infer speaker or
confirm the individual or employer. It separates ambiguous
numeric dates, partial, invalid and bare-year mentions.
This is a limited test of the fixed expression segments,
not a general purpose date extractor. A time bound can
still refer to a conditional event. No label, model
request, signal, trial count, outcome or holdout changes.

In Conda deepstock use [the archive reader](../../scripts/us_h2_expression_dates.py)
on the quantitative computer and the [assignment check](../../scripts/report_us_h2_expression_dates.py)
on the server. Send only compact evidence. Retain text,
names and offsets on the original source host.

```bash
python -B -m scripts.us_h2_expression_dates --save
python -B -m scripts.report_us_h2_expression_dates --save
```

- Source SHA-256 `e049e3a3f7a9be505bfb45835a9684a253e8f819ec55c137904a366ac1ddf21c`.
- Assignment SHA-256 `44a56b497962aabd73f66054fb9b6091a1cff22e8243459f8f11ff9ffadd604a`.
