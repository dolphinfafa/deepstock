# Comparing the 2024 source passages to SEC evidence

December 28, 2026 in China. Set the matching procedure during
the [fixed capture](us-departure-source-preflight-20261228.md).
No new requests. The original [SEC sample](us-departure-source-scope-20261228.md)
is complete. Its original H2 decision remains closed.

1. On the existing server replay all original responses and
   their acquisition checks. Require exact CIK, filing date
   and accession on each selected row. Keep different accessions
   on that day and unrelated rows in the old intervals separate.
   Count missing or duplicate primary texts, empty fields, all
   classification rows, repeated paths at each taxonomy level
   and distinct filings with each category. Count each filing
   once. A duplicate primary text cannot supply a unique section.
2. Use literal Item 5.02 with a word boundary and the same
   diagnostic allowing words joined to the number as in the
   [results filing check](us-source-pilot-20261225.md). Test
   the original section extraction without adjusting the original
   rule. Distinguish a role, departure and appointment word in
   a passage from grammar directly linking a role to departure.
   Preserve negations and conditions as limitations. Separate
   text in the provider body from provider supporting passages.
3. Compare **whole** supporting passages against each other
   source, with no partial rescue. Normalize with Unicode NFKC,
   case folding and letters and digits only. This tolerates
   spacing, punctuation and capitalization. It cannot establish
   that important punctuation is preserved. Do not compare an
   empty passage. Check containment in the provider text and
   separately in the SEC section or the SEC body.
4. Pass only the original public key and irreversible integrity
   receipts to the quantitative computer. No names, quotes,
   provider categories, text files or individual SEC decisions
   move. Require at least 32 normalized characters for a sliding
   check. Include length and a SHA-256 digest bound to that
   accession and role. Deduplicate passages within a filing
   before scanning. Check for exact normalized section equality
   separately. Report missing or short passages and texts that
   could not be located. Do not treat non-matches as incorrect
   labels. Retain the original filed section and broader filing
   as separate tests, with the section reported first.
5. Report aggregate overlap with the existing diagnostics only.
   A matched passage need not describe that officer, an actual
   exit or an unexpected event. Neither approach establishes
   accuracy or historical availability. No person-level output,
   outside inference, investment test or sealed data.
