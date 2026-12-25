# How the H2 rule reads departure language

December 25, 2026. This is a measurement check on the retained development
selection. The [original evaluation](sec-m3-development-20261224.md)
and its calendar caveat stand. No change to the two recorded trials,
the 2025-2026 holdout, eligibility or trading authority follows.

## What the wording can establish

The [SEC Form 8-K](https://www.sec.gov/files/form8-k.pdf#page=27) uses
Item 5.02 for departures, appointments and compensation arrangements.
The [existing rule](../../src/deepstock/strategies/us/sec_events/rules.py)
allows the role, departure and abruptness terms to come from different
parts of that section. A synthetic example such as "A CFO payment is due
if employment is terminated for cause" satisfies the wording requirement.
It does not establish a real departure. The same word can satisfy both
the departure and abruptness tests.

- In 168 records, disagreement was the sole abruptness marker. For 164,
  at least one occurrence had a nearby negation. For 163, every occurrence
  did. These flags can include denials of a disagreement.
- In a separate 354 records, the only markers were terminated, for cause
  or both. At least one occurrence had a nearby conditional term in 154
  records and all occurrences did in 94. A contract can describe future
  conditions without reporting a dismissal.
- Both officer roles appeared in 260 sections. Only 271 had all three
  kinds of terms together on one normalized line. Markup can split or
  combine lines. No line-level result identifies the affected individual.

The [fixed protocol and denominator correction](us-departure-context-plan-20261225.md)
define the two word windows. The 163 and 94 are context alerts. Neither
count estimates the false positive rate. Terms can govern other phrases,
refer to another person or occur alongside a real event. The review
cannot measure missed events outside the selection. Do not remove rows,
infer a direction, tune a rule or recompute performance from these flags.
A future measurement review would need independent labels for the person,
employer, effective date, actual departure and the scope of each denial
or condition, without access to subsequent returns.

## Reconciliation

The pinned report counted 1,283 selections. The original runner excluded
three at the window boundary before saving the event file. All 1,280
retained accessions are distinct and represent 446 issuer CIKs, including
five records without enough beta history. No missing identifiers were
reconstructed. Counts are per retained record and decision year. D denotes
disagreement only and T denotes termination terms only. Any and all refer
to occurrences with the prescribed preceding words within each group.

| Year | Rows | D | D any | D all | T | T any | T all | Both roles | Same line |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2015 | 135 | 9 | 8 | 8 | 45 | 17 | 11 | 24 | 25 |
| 2016 | 116 | 10 | 10 | 9 | 40 | 19 | 9 | 20 | 22 |
| 2017 | 134 | 13 | 13 | 13 | 47 | 19 | 13 | 24 | 26 |
| 2018 | 113 | 14 | 12 | 12 | 32 | 15 | 8 | 15 | 23 |
| 2019 | 135 | 18 | 18 | 18 | 38 | 17 | 10 | 38 | 29 |
| 2020 | 136 | 21 | 21 | 21 | 30 | 15 | 8 | 35 | 31 |
| 2021 | 115 | 20 | 20 | 20 | 32 | 15 | 9 | 20 | 19 |
| 2022 | 141 | 22 | 22 | 22 | 39 | 13 | 9 | 35 | 32 |
| 2023 | 138 | 22 | 21 | 21 | 31 | 13 | 10 | 27 | 37 |
| 2024 | 117 | 19 | 19 | 19 | 20 | 11 | 7 | 22 | 27 |
| Total | 1280 | 168 | 164 | 163 | 354 | 154 | 94 | 260 | 271 |

A second pass read preceding words in reverse order without the context
regular expressions. It reproduced all six D and T counts in each of
the ten years. Marker counts below count each term once per record and
can overlap. Whitespace inside matched terms is collapsed.

| Abruptness term | Records |
| --- | ---: |
| acting ceo | 1 |
| acting cfo | 2 |
| acting chief | 67 |
| disagreement | 257 |
| effective immediately | 417 |
| for cause | 134 |
| interim ceo | 18 |
| interim cfo | 16 |
| interim chief | 282 |
| interim president | 23 |
| leave of absence | 26 |
| terminated | 417 |
| with immediate effect | 5 |

## Evidence and reproduction

On the quantitative host, run the [offline reader](../../scripts/report_sec_departure_context.py)
in the original checkout with the retained archives.

```sh
conda run -n deepstock python -B -m scripts.report_sec_departure_context
```

The reader checks the event and result digests, trial ledger, report and
document manifest. It projects only identity, dates and saved text-rule
fields. Each primary capture must match the original provider, endpoint,
URL, response status, observation time, normalized text and rule output.
The ordered receipt digest is
`af80e6688a81eae9ae8cf759ded702e97c754e20e4a748f6a7e66986b354a48b`.

For 11 accessions the saved primary path uses a different CIK. The
[original archive builder](../../scripts/build_sec_event_history.py)
keeps one document per accession after ordering by accession and CIK.
Both issuer archives in each case contain the same 8-K with Item 5.02,
primary filename, filing date, acceptance and report date. This verifies
the document link. The employer and person still need separate attribution.
Raw captures, event identifiers and row-level results remain on the
quantitative host. No price series, return fields or new data service
were used.
