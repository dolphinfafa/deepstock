# First-pass evidence in the 1,434 earlier listing documents

December 28, 2026 in China. **1,331 documents met the
joint reading checks. The remaining 103 are unresolved.**
This is a document count. Some issuers have more than
one version. No provider name was fed to either reader.
Neither an issuer-level decision nor a date of past
availability follows from a successful reading.

The [reading plan](cn-monthly-printed-names-plan-20261228.md)
and [original schedule](cn-monthly-listing-title-coverage-results-20261228.md)
limit both PDFium and pypdf to 24 pages per document.
The two readings must identify a listing announcement,
one expected security code and date, and the same sole
labelled security name, with no reading issue. Multiple
explicit names or dates, unreadable pages and other
headings remain separate. For example the 601399
relisting mentions both the old and new designations.
Do not infer ordinary status from a successful read.

| Archive | Files | Both printed names agree | All checks | Missing one or more |
| --- | ---: | ---: | ---: | ---: |
| Server | 370 | 343 | 335 | 35 |
| Quantitative computer | 1,064 | 1,011 | 996 | 68 |
| Combined | 1,434 | 1,354 | 1,331 | 103 |

Reasons overlap. There are 80 name, 69 code, 50 date,
32 heading and 22 reading issues. Two files have an
explicit extraction exception, one on each host.
Preserve both 002396 and 002398. Keep the [13 master
exceptions](cn-monthly-exception-originals-results-20261228.md)
outside this denominator. The issuer reconciliation with
the historical name series is deferred to discussion.

## Reproduction

The [local reader](../../scripts/report_cn_monthly_printed_names.py)
uses the retained private text cache and verifies the
original document hash. In Conda deepstock run
`python -B -m scripts.report_cn_monthly_printed_names --host server --save`
or use `--host quantitative` for Windows. No network or
language model is involved. Both reports keep the
original strategy masks and holdout restrictions.

| Record | SHA-256 |
| --- | --- |
| Server bounded text | `dc07b7ef2d49877d82f27de8eb55997fe1e24f8e88e1bc455de3517fa24b97a2` |
| Windows bounded text | `dfc553c07556680f1011493b8d0b8031a96dbb19b956b1e24550862cf39161e9` |
| Server review | `c3154e06f5fd5c7eae880b915bf974aae026b40905672c3893a397662e50c842` |
| Windows review | `56ba82f5c85732e06107c7cef5e6b0d040d476004dbdc545147bc4d0fe58e9a4` |
