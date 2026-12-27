# Lost receipt sensitivity for the original SEC pilot

December 27, 2026 in China. The [earlier receipt check](us-feed-clocks-results-20261227.md)
found two discoveries after the decision instant even on dates
with complete minute coverage at that instant. For operational
diagnostics, use the same closed December 7 to 24 session dates,
13,562 original SEC observations, 3,155 accessions and 1,274 A4
timing cases. Do not extend the historical window.

1. Verify the retained raw response and original header for the
   39 initially unparsed accessions. Distinguish transport,
   structure, timing, registrant and item failures. Identify
   remaining missing evidence on the original clocks. Never use
   a replay as evidence that a parse succeeded in real time.
2. For every first feed observation, count distinct successful
   broadcasts strictly before the original 09:00 decision time
   that still contain the accession. Handle the last 100 without
   assuming that a later broadcast exists. Verify repeated
   accessions and distinct registrants without double counting.
   Check the first and last occurrence against retained bytes.
3. For the first one and first two successful broadcasts of
   each accession, independently model their absence. Use actual
   subsequent observations and the retained index receipt to
   bound the earliest possible rediscovery. Give the hypothetical
   replacement zero additional processing time and respect public
   time. Compare this optimistic bound with actual readiness and
   separately the fixed 30-minute A4 clock. Do not backdate
   headers, turn these scenarios into trials or infer a change in
   production. Split originally parsed, replay-only and unresolved.
   Within the original included cases, identify Item 2.02 and
   Item 5.02 by all reported items, preserving overlaps.
4. Report filing, broadcast and session denominators separately.
   Retain all failed evaluations, the original calibration and the
   locked historical sample. No prices, new SEC requests, accounts,
   scheduling, collector writes, threshold or strategy changes.
