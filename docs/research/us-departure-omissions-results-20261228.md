# Marked omissions in the 2024 5.02 source comparison

December 28, 2026 in China. **16** of the 91 unverified
complete passages have all explicitly separated parts in
order within the original SEC Item 5.02. They affect 13
filings. Another passage has complete ordered parts only in
the body. Keep all **91** in the original unverified category.
Finding the parts cannot identify the meaning of omitted text.

## Scope and independent checks

Use the [original 117 filings](us-departure-source-results-20261228.md)
and [prespecified test](us-departure-omissions-plan-20261228.md).
The 230 provider classifications repeat two passages within
their original filing. Among 228 distinct normalized citations
there are 201 with no literal marker, one with a marker at the
edge only and 26 with internal omissions. No inconsistent
duplicate split was found. The markers use consecutive dots.
Two of the 228 have an empty edge piece, including one with
internal omissions.

| Whole citation location | No marker | Edge only | Short internal piece | All pieces eligible | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| SEC Item 5.02 | 124 | 1 | 0 | 0 | 125 |
| Other body only | 12 | 0 | 0 | 0 | 12 |
| Unverified | 65 | 0 | 6 | 20 | 91 |

The eligible 20 passages contain 49 nonempty parts in 16
filings. Keep the 32-normalized-character minimum for every
part. Do not drop a short word to get a longer match. In each
region require unique, ordered, nonoverlapping occurrences
with at least one actual gap. Search the body independently
of the section. A repeated occurrence is ambiguous even if
only one suitable sequence could be assembled.

| Evidence on the same 20 | In item | Only in body | Incomplete |
| --- | ---: | ---: | ---: |
| SEC originals | 16 | 1 | 3 |
| Provider text with original extractor | 13 | 4 | 3 |

Rows are marginal counts. The original provider extractor
is retained here. The [spacing comparison](us-departure-coverage-results-20261228.md)
remains separate. Twelve of the 20 passages belong to filings
whose original normalized sections were already equal. An
omission can occur without any section-level difference.
The 17 whole-body observations on the SEC host span 14 files.

These comparisons cannot establish a role, unexpected exit,
absence of negation, or an actionable timestamp. No passage
was recoded. Keep both failed Stage 1 tests, the descriptive
families, the 2025-26 restriction and the independent operating
sample unchanged. No new source request, subscription, label,
performance review or trading trial.

## Offline reproduction

Use Conda deepstock. The [provider inventory](../../scripts/report_us_departure_omissions.py)
on the development server uses public keys, counts, ordered
normalized lengths and digest receipts for the cross-host
comparison. Run the [SEC verification](../../scripts/report_us_departure_fragments.py)
on the quantitative computer. Keep individual records, words,
taxonomy labels and positions on their original hosts.

```bash
python -B -m scripts.report_us_departure_omissions --save
python -B -m scripts.report_us_departure_fragments --save
```

| Receipt | SHA-256 |
| --- | --- |
| Provider | `1e1ba44b0cff3359805a93333c7c2aaa5c2b09a37d2efa8ba53d12570a7e4827` |
| Public keys and integrity receipts | `111643b6e9cbcb1a4ccb7299c45994453f9515630519d874ca796710820796d7` |
| SEC verification | `019b016a9162fa3fde568369c171276efd072e4ce3f77805c7d8e000c0fabb68` |
