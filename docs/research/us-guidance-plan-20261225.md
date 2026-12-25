# Guidance reading protocol, December 25

Apply the [locked development sample](us-source-plan-20261225.md) order.
Inspect the first eight documents per quarter. Use the primary and linked
material for the same announcement. Preserve absences, unreadable evidence
and conflicts. Exclude safe-harbor wording, old expectations, analyst
expectations, dividend declarations and general optimism. An actionable
statement for this exercise is a specific forward operating or financial
expectation attributable to the issuer, even if it covers a single metric.

Keep the following states.

- `stated` covers explicit forecasts without an identified revision.
  Do not assume initial issuance or infer a change from year-over-year growth.
- `up`, `down` and `maintained` require an explicit comparison to earlier
  issuer guidance. A narrowed range with both endpoints moving inward
  receives `narrowed`. A withdrawal receives `withdrawn`.
- `mixed` preserves different directions across metrics. `ambiguous`
  preserves insufficient evidence for direction or scope. `absent` means
  that no qualifying statement was located in the reviewed material.

Compare an assisted textual reading with a case-insensitive fixed phrase
search in whitespace-normalized selected exhibit text. The rule looks
for a revision or confirmation. Record all verb hits without estimating
direction. It deliberately has no numerical comparison or negation logic.

```text
\b(?:raise(?:s|d)?|increase(?:s|d)?|lower(?:s|ed)?|decrease(?:s|d)?|reaffirm(?:s|ed)?|reiterate(?:s|d)?|maintain(?:s|ed)?|narrow(?:s|ed)?|withdraw(?:s|n)?)\s+(?:[\w-]+\s+){0,4}(?:guidance|outlook)\b
```

A case with an isolated forecast but no evidenced comparison is negative
for that narrow comparison test. Keep ambiguous cases separate. Report
agreement counts only. The reading comes from the same underlying documents
and has no independent adjudication. Retain short evidence locators or
digests with document identifiers. No historical model performance,
price prediction, automated trading authority or paid inference follows
from the exercise.
