# Frozen ordinary news queries for the 2024 Item 5.02 review

December 28, 2026 in China. Keep the
[original cohort and channel rules](us-departure-channel-scope-20261228.md).
The server verified all 203 earlier news receipts and the
117 public keys. No old window overlaps any proposed lookup.
Preserve the 9 without a usable symbol. The 105 with one and
3 with two yield 111 uses. The union of the intervals for
each symbol, merging strict overlaps only, contains 109
requests. The ordered request, parameters and original
row indices have SHA-256
`e240f1dbe423768993e1d5ef07a5a142d3d4d453c099c4a3154bdb8f9fe94f22`.

- Use the existing server subscription and ordinary stock news
  endpoint only. Request once per frozen symbol and interval,
  with inclusive beginning, exclusive end and 1,000 maximum
  entries in ascending publisher time. Verify every returned
  ticker membership and timestamp. Stop on a full page,
  continuation, redirect, error or limit. Keep a local receipt
  for review. No fallback query or automatic retry.
- Serial, at least 14 seconds between calls, at most 4 MiB of
  decoded content each and 128 MiB overall. Leave 12 GiB plus
  64 MiB free. Preserve the pinned order, exact raw responses,
  retrieval timestamps and hashes on the licensed host only.
  Reopen and verify offline before analysis.
- Expand only to the original intervals. Keep each use, also
  count unique article IDs per filing and repeated URLs.
  No external article requests. No licensed data transfer.
  No spend, trial, outcomes or strategy change. Conda deepstock.
