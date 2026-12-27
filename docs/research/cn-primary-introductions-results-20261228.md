# C1 identities from the original printed introductions

December 28, 2026 in China. Rechecking printed evidence for 33
company names resolves **70 additional issuer-months** across
eight companies and 58 month-ends. Of these, 56 had a quote and
normal status. Only 33 also pass the field and sole unmarked
version checks, including 27 of the 56. The earlier 80 positive
decisions in this review all survive. There is no change to any
amount, date, return, original series or admission.

## Evidence within the 679 primary exceptions

| Cumulative requirement | Before | After | Before, normal quoted | After, normal quoted |
| --- | ---: | ---: | ---: | ---: |
| Cases | 679 | 679 | 531 | 531 |
| Agreeing reported amounts | 641 | 641 | 515 | 515 |
| Also an issuer for every role | 354 | 424 | 281 | 337 |
| Also field checks | 241 | 274 | 174 | 201 |
| Also sole unmarked publication | 106 | 139 | 76 | 103 |

Reconcile the [same 367 cases](cn-primary-anchor-results-20261228.md)
without changing the original date, path or status. Gains by
permanent code are 600744.SH (19), 000488.SZ (18), 000155.SZ (8),
600594.SH (8), 000939.SZ (6), 002278.SZ (6), 600186.SH (4) and
000758.SZ (1). All additions except those on 000155 and 000939
were normal quoted, across 52 cutoffs. The 73 cases without
numerical agreement among 810 earlier exceptions and the
[240 provider gaps](cn-development-evidence-results-20261228.md)
remain separate from issuer identification.

## How the names were checked

Apply the [frozen scope](cn-primary-introductions-plan-20261228.md)
to all 33 and keep the other 78 as controls. Reproduce file
digests and compare two Poppler text orders with independent
PDFium and pypdf results through page ten. Never count two
Poppler readings as two engines. Require a complete and uniquely
assigned legal name compatible with the existing issuer history.
Preserve competing dates, codes, names and title warnings.

- Seven cases have a matching printed code with independent
  readings. Nineteen have the name without that direct check.
  Of those, 17 also have an earlier eligible publication with
  an explicit code. The other two both concern 000511.
- Of the remaining seven, three show competing names, two have
  marked titles and two lack sufficient evidence. The two
  period controls with apparent direct readings keep their
  prior missing-caption warnings.
- The 19 searches have 58 distinct earlier candidate forms.
  Recheck 46 on the development computer including two full
  reports previously read for amounts. Two other forms were
  held on the quantitative computer, including an uncertain
  000155 reading. Ten have no checked reading. Apply period
  vetoes even to an otherwise usable cover. Never treat missing
  files as affirmative evidence.

## Reasons left open in this comparison

| Remaining combination | All | Normal quoted |
| --- | ---: | ---: |
| No qualifying earlier form | 74 | 61 |
| Marked title | 51 | 46 |
| Competing period | 36 | 23 |
| Missing name | 18 | 13 |
| Different code detected | 15 | 12 |
| Missing name and period | 10 | 10 |
| Incomplete interval and marked title | 7 | 7 |
| No qualifying earlier form and another code | 6 | 6 |
| Total | 217 | 178 |

These cover 37 issuers and 79 cutoffs, including 31 issuers
and 71 cutoffs in the normal quoted slice. Keep records with
a missing company name under the original reason until confirmed.
Two previously mixed cases still have period objections.

## Offline replay

Use Conda deepstock on both hosts. Run the first command on
the quantitative computer. Pass only the version receipt and
hashed cover reading to the development host. Run the other
two commands there. No new downloads or holdout review.

```bash
python -B -m scripts.report_cn_existing_anchor --save
python -B -m scripts.cn_primary_introductions --save
python -B -m scripts.report_cn_introduction_links --save
```

| Evidence | SHA-256 |
| --- | --- |
| Previously held cover | `cd1bacd576bd59aaa92fcb4b2a4a3b423ea305adeb81a4ea78b6c559bb42d174` |
| Introductions | `fb19155f05f0ca8dfb74a86c1909bf905574fd6851515dd15fa725c3c5264e27` |
| Reconciliation | `88a012eb89d719ae1547f261f2e35865b6c9b3eea8fdfbd5dbd38e5204d96558` |
