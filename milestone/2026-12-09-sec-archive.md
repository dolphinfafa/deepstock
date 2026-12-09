# 2026-12-09 Work Log

## US SEC event study operations and review

- Reconciled the December 7 pilot index under the Windows collector lock.
  Recorded 4,166 rows, 217 distinct 8-K family accessions, zero unparsed
  lines and zero missing feed accessions. The pilot counted it as complete.
- Started the 2014-01-02 through 2026-12-07 Windows history index build.
  Queued the existing crosswalk, submissions, calibration and live
  comparison stages conditional on a complete index manifest.
- Synced London Mac `codex/main` to `6a3fe19`. Imported its M3 `0b9d3c6`
  for review and reproduced 37 related test passes. A synthetic boundary
  test confirmed development-stage December entries can use January 2025
  exit prices. A filing without the Item 5.02 section can also be evaluated
  as an abrupt departure from another section. These require correction
  before the M3 study is approved.
- Exported and hash-verified SPY and all 11 SPDR sector benchmarks through
  2026-12-07. Started a fresh Windows stock inventory after finding three
  development-universe members without a previous price file.
- Found listed gzip-only daily indexes in the SEC's 2014 Q2 directory.
  Added support for the listed compressed files, retained the compressed
  response bytes when delivered as gzip, and kept the existing completeness
  requirements. The 2014-12-31, 2016-03-31 and 2016-06-30 filings appear
  in SEC quarterly master indexes even though their daily files were not
  listed. The two 2016 quarterly probes hit the response-size cap and
  establish presence only. Federal Register orders confirm federal office
  closures on 2014-12-26, 2018-12-24 and 2019-12-24. No missing workday
  was marked complete on the basis of these diagnostics.

- The first resume on `29ae588` recovered all 64 gzip-only dates and
  left 17 unresolved dates from 3,239 checked. The official daily
  directories confirm none has a named daily index. Registered A2 before
  recovery to distinguish seven federal closures and ten quarter master
  candidates. The quarter ZIP pipeline records its own source and exact
  filing date. A1, the trial rules, and the live schedule are unchanged.
- Windows release `9541a02` resolved all 17 dates across two passes, with
  seven documented closures and ten quarterly recoveries. The index
  manifest reports 3,239 dates checked with zero gaps. The 2016 Q1 master
  contains one unnamed unrelated fund filing. Required issuer names
  remain mandatory for every recovered study row.
- The first native CIK crosswalk attempt found that Norgate reports no
  terminal quote date for 654 security master rows. Native SDK inspection
  and a SPY check confirmed the empty response is decoded as `None`.
  Open lifetimes use the membership capture's as-of bound for matching.
  A missing terminal date in a delisted ticker or malformed value stays in
  review. December 7 and 8 are complete in the live pilot.
- The Windows index files confirm 2,318 in-scope filing rows recovered
  across the ten missing daily indexes. Initial mapping found that 1,305
  Norgate display names end in the share-type label `Common`. Strip that
  terminal label from Norgate names only. The submissions stage now
  refuses an empty candidate CIK list. The 98% mapping threshold remains.
