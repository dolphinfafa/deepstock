# Departure marker context review

The original [H2 results](sec-m3-development-20261224.md) and
[unchanged text rule](../../src/deepstock/strategies/us/sec_events/rules.py)
motivate a measurement check. The rule searches the full Item 5.02
section for several terms. The [SEC form](https://www.sec.gov/files/form8-k.pdf#page=27)
covers several types of disclosure in the same item, including directors,
officers and compensation. A word can describe someone other than the
officer or a contingency in a contract.

## Fixed scope before reading the sections

Read the 1,283 already selected development records only, including
incomplete historical windows, from the identified H2 result file.
Project just identity, date and saved text-rule fields. Count distinct
documents separately. Require the verified original compressed result
and trial ledger. Check primary-document captures, original issuer and
accession links, the section, every stored rule field and the integrity
of the retained evidence. Preserve omissions or mismatches as failures
of verification. Do not replace or augment the selected events.

Use the first qualifying section returned by the current rule. Keep
its normalization and marker boundaries. Inspect these properties.

- Count records mentioning each marker and those whose only marker is
  disagreement. Within this latter group, count any and all occurrences
  having a preceding no, not, never or without separated by at most
  nine intervening ASCII words and whitespace only.
- Count records with no markers beyond terminated or for cause. Within
  this group, count any and all such occurrences preceded by if, would,
  could, may, might, should, unless, without or in the event within
  twelve intervening ASCII words and whitespace only.
- Count sections with a role, a departure term and an abrupt marker
  together on at least one line of the existing normalized text. Count
  events with one or both roles. Line breaks can come from markup.
- Count the results separately by decision year and by unique accession.
  Keep all event identifiers, document text, captures and individual
  measurements on the quantitative computer. Record only aggregate counts
  and verification digests outside it.

The context checks can both miss and overstate negation or contingency.
They do not decide whether anyone left, why they left or whether the
baseline was correct. No alternative event set, direction, return,
performance test, new threshold selection, paid service, external model
or holdout evidence is part of this work. Keep the original two trials
and their results unchanged.

## Denominator correction before context counts

The original plan above incorrectly expected the saved file to include
all 1,283 selections. A count of identifier and rule fields found 1,280
records and 1,280 distinct accessions for 446 CIKs. The pinned
`report.json` confirms 1,283 selected, three removed by the holding-window
boundary, and no identifiers for those three in its selection summary.
The original runner calls `restrict_to_window` before saving the event
file. Use exactly the 1,280 retained rows, including the five without
sufficient beta history. Keep the three excluded cases unmeasured.
Do not reconstruct their identities, rerun selection or limit this
review to priced events. This amendment follows the file and rule
schema checks and precedes counting marker frequencies or context.
