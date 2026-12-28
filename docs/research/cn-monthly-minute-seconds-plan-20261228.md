# Test precision without moving the original halt clocks

December 28, 2026 in China. Freeze every day with a
strictly interior positive label under the
[earlier comparison](cn-monthly-minute-boundaries-results-20261228.md).
The 24 ordered records contain symbol, day, main and
focus flags, prior volume check, timing group and the
full original intervals. Their digest is
`37bae0fa099e4cabfc3556ccf472f74930f7e54c5e6acffaf9ff9c93c0a06372`.
Keep all 24, including seven outside the 307 and seven
without a complete volume match. Do not change the
original start, end, day, volume, or the month applied.

- Compare each observed pair of endpoints to the
  [dated copies](cn-monthly-minute-notices-plan-20261228.md)
  on the same security and date. Preserve the
  [prior 600455 comparison](cn-monthly-minute-clocks-results-20261228.md).
  Separate equal endpoints, offsets with known seconds,
  differences in whole minutes, and unknown or conflicting
  intervals. No attempt to force a fit. Treat a time
  without seconds as minute precision.
- For each of the two available timestamp sources test
  a label strictly inside a halt, the whole prior minute
  and the whole following minute. For an end label whose
  preceding minute straddles a reported start with explicit
  seconds, count the seconds potentially available before
  that start. Keep zero seconds separate. Check all
  adjacent interruptions as well as the interval at hand.
  A single minute bin cannot identify individual trades.
- Separate main, month-edge, and other days, with and
  without the earlier complete volume check. Report
  remaining and missing evidence explicitly. No new
  fill rule or retrospective admission. Use only the
  existing development archive under Conda deepstock.
