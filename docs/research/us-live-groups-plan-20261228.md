# SEC event identity over successive filings

December 28, 2026 in China. Use the [verified filing parties](us-feed-issuers-results-20261228.md)
from the original December 7 to 24 operating window. Retain the
3,155 accessions, including those first recovered from the earlier
December 4 daily index. Use only the quantitative host's closed
raw receipts and an in-memory snapshot. No new requests or writes
to the pilot database.

1. Reconcile original event links and buckets from filings,
   priority rules, actual discovery, header and public clocks.
   Count filings, issuer links and first events separately. Retain
   ties and ambiguity. Preserve the 39 parsing failures regardless
   of later replay status.
2. Check all retained amendment links to their original filing by
   issuer, period, acceptance order and overlapping item. Exclude
   the two generic items under the existing rule. Distinguish an
   absent period, an original outside the visible archive, multiple
   candidates and a unique link. Do not count an amended filing
   with an existing link as an independent new event. Distinguish
   availability at linkage from discovery later in the fixed window.
3. Verify the existing three-EDGAR-business-day first-event rule
   by CIK and primary type. Anchor each group on its first
   observation and preserve tied public times. Compare immutable
   assignment order against public-time order and the actual
   available information. Identify any late arrivals, discrepancies,
   ambiguous order or left censoring. Retain calendar closures.
   Report Item 2.02 and 5.02 including secondary items separately.
4. No relabeling, trading, price or return join. Preserve all
   historical trials, 30-minute timing, proposal and approval
   records, and sealed study data.
