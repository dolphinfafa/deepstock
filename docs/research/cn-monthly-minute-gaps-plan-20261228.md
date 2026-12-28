# Locate missing minute labels in the fixed development panel

December 28, 2026 in China. The [first comparison](cn-monthly-minute-volume-plan-20261228.md)
found 61 incomplete monthly dates, all on the Shanghai
venue, with 70 incomplete across the 1,852-date panel.
Check the raw full and partial grids again using the
same files and exact day predicates. Reopen the exact
source hashes on Windows. Retain the original grid and
all outcomes of the original test. Do not ask a provider
for new data.

- For each original partial grid retain only the time of
  each missing label. Report any duplicates or unexpected
  labels. Check if missing stamps are 09:30 or 10:30,
  immediately before the first positive stamp, or later
  in the day. Retain controls and each venue. Compare
  partial-grid incidence with all other same-venue dates.
  No zero fill and no inference of an opening price.
- Check whether a first-minute or last-minute omission
  would align an otherwise inconsistent full grid, using
  only the unmodified first and final printed volume. Check
  the 09:30 auction label separately. Include the reverse
  sign and retain zero-size effects as no change. Test on
  matched controls too. This is a counterfactual source
  check only. No imputation, fitted amount or export of
  volumes. Only derived verification data can cross hosts.
- On the server, check against every individual primary
  daily observation. Retain 307 disputes, 269 ordinary
  controls and all 1,276 other dates. Keep the 66 primary
  dates and later slots separate. No holdout, new rule,
  return, admission or data correction. Conda deepstock.
