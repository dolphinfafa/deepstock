# Test for complete repeated fields in the 2024 SEC documents

December 28, 2026 in China. Use only the archived
[ordinary news](us-departure-news-results-20261228.md)
and [filings and attached documents](us-departure-issuer-language-results-20261228.md).
Retain the 117 original accessions, 537 filing and article
pairs, nine without symbols, 26 without articles and 53
without exhibits. Keep direct wording and ticker-only links
separate. No new source request.

- On the licensed host apply the existing [normalization](../../scripts/report_us_departure_sample.py)
  to each entire title and each entire description separately,
  then the existing [32 character minimum](../../scripts/report_us_departure_extracts.py).
  Preserve omissions and short fields. No finding based on
  names, partial headlines, short phrases or token similarity.
  Deduplicate comparison requests within an accession.
- Pass only public filing keys and sorted unique length and
  SHA-256 pairs with the existing accession-specific domain.
  No provider ID, name, text, URL, symbols, source attributes,
  field identifier, article order or timestamps. Keep private
  mappings on the licensed server.
- On the quantitative computer compare each complete digest
  against the retained normalized Item 5.02 section, full
  original primary and each separate normalized visible
  Exhibit 99 within the same filing. Keep overlaps. Never
  concatenate two documents. Recheck the native evidence and
  preserve each competing attachment. Return verified digest
  matches and public filing controls only.
- Count filings, pairs, separate titles and descriptions,
  direct language and wire labels. Compare publishers to
  acceptance using the existing exact clock checks. Where
  possible count overlaps with all ten direct primary phrases
  and six direct exhibits. A match establishes shared wording.
  Failure to match cannot rule out rewriting or independent
  sourcing. No admission, prices, labels, returns, trial,
  new services, operating changes or restricted periods.
  Conda deepstock on each host.
