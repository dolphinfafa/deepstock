# Consolidate C1 historical timing evidence without changing the original feed

December 28, 2026 in China. Apply an offline supplement to
all 2,112 disputed development sessions. Compare the published
[2,112-date register](cn-monthly-halt-candidates-results-20261228.md)
and [65 exceptions](cn-monthly-halt-edge-times-results-20261228.md).
Do not use this file as a strategy input.

- Keep all original date, issuer, security, row hash,
  evidence, raw clock and conflict links. Use the 37
  newly bounded cases only where no earlier timing exists.
  Preserve starts explicitly printed to seconds, including
  those rounded into the opening minute. A printed minute
  does not identify the second within it.
- For every one of the 307 monthly cases, check activity in
  all available masks against the actual periods. Retain
  both distributor totals, both minute grids, controls and
  interval disagreement across readings. Keep missing
  readings apart from zero. Distinguish month-end, the
  next session and the remaining four days, and compare
  before versus after the listing-age check.
- Distinguish activity strictly before, at, within and
  after stated periods. Review the previous and subsequent
  minute conventions separately. Only a full minute strictly
  inside under both readings counts as a robust interior.
  Record contradictions, unsupported starts, stale or
  incomplete recordings and conflicts. No missing bound
  may be derived from a first observed volume.
- Return a complete lookup for a specific historical symbol
  and date. Keep evidence and source hashes available for
  a later independent correction review. No changes to
  flags, admitted data, trading, scores or locked periods.
  Server Conda deepstock only. No new data requests.
