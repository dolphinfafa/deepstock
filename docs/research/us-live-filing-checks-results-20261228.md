# SEC originals behind nine pilot amendments

December 28, 2026 in China. The two amendments without an
operating link that explicitly cite a filing in the observed
period have **three** corroborated original candidates. Their
report periods all differ. The same-period competitor concerns
debt. Preserve all seven observed links and 38 missing links.

## Scope and controls

The [plan](us-live-filing-checks-plan-20261228.md) fixes the union
of the observed links, the unamended originals at the same CIK
on the cited dates and the same-period candidates. It includes
eleven originals on nine issuers, covering nine of the 45
[observed amendments](us-live-amendments-results-20261228.md).
There is no expansion to a different issuer, date or archive.

The [preflight](us-live-filing-preflight-20261228.md) verified all
eleven sequence-one URLs and excluded a single file already
present by name in the sealed store. Keep only the pilot header
and amendment evidence for that case. No contents were opened.
The quantitative computer received the ten remaining primary
8-K documents once from the free SEC archive between 17:36:16
and 17:36:30 UTC on December 27. The 529,967 decoded bytes and
the prior 8-K/A receipts verified offline. The receipt times
are actual research observations, too late to justify a change
in the pilot's original decisions.

## Separate the forms, pairs and citations

| Operating decision | Amendments | Candidate pairs | Same report period | Same substantive item | Filing date cited | Accession directory | Original text reviewed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Linked | 7 | 7 | 7 | 7 | 6 | 5 | 6 |
| Unlinked in this check | 2 | 4 | 1 | 3 | 3 | 0 | 4 |

- Six reviewed links share subject terms in the body, independently
  of the date test. A directory link may point to an exhibit.
  Preserve the seventh unreviewed original in the denominator.
- One unlinked amendment gives December 10 as its report period.
  It cites filings on December 11 and 14 with November 10 and
  December 11 periods. Both originals have Item 5.02. The
  corresponding paragraphs have one and four matching name
  spans respectively. A single parent would discard evidence.
- The other has a December 14 period and cites the December 14
  original with a December 10 period. Verify the same personnel
  item, one name span and the same office description. A
  December 17 original with the matching period has Item 2.03
  and debt language. Neither a shared period nor an item test
  alone establishes the parent.

The six reviewed name spans count occurrences in pairs. They
do not count independent people or classify a departure. The
other 36 unlinked amendments remain outside this review. Keep
the pilot's existing decision, timestamps and boundary uncertainty.
No link change, historical sample, outcome, order, trial or fee.

## Replay

From Conda deepstock on the quantitative host run the two
commands without the retrieval switch. Retain all texts, people,
reviewed offsets, hashes and classifications locally.

```bash
python -B -m scripts.report_us_pilot_originals --save
python -B -m scripts.report_us_pilot_pairs --save
```

| Output | SHA-256 |
| --- | --- |
| Original receipts | `a1b50d5aa4e690a5e72ea1a289610ddc4fe6c3d03145d13c64ff79fe35d877c4` |
| Pair checks | `840b59565f27a78bf3a62a04dd94a512292c77c7e8a54269dd65b01b2d5cd690` |

The [next source audit](us-departure-source-plan-20261228.md)
is restricted to the 2024 development records. It is independent
of this operating sample.
