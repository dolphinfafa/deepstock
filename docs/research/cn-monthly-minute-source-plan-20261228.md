# Independent historical minute volume for the fixed 307 monthly disputes

December 28, 2026 in China. The [earlier plan](cn-intraday-activity-plan-20261226.md)
predates the search for another source. None of the 307
disputed monthly observations had an available five-minute
grid in that source. A public [Hugging Face research snapshot](https://huggingface.co/datasets/neigezhu/china-a-share-1min-ohlcv)
describes historical minute data since January 2010 and
volume in shares. The [source card](https://huggingface.co/datasets/neigezhu/china-a-share-1min-ohlcv/blob/main/README.md)
describes a retrospective merge. Its source independence,
timestamps, coverage and data quality are unverified.

1. Reopen the original 5,416 issuer-days, including all
   2,112 disputed observations. Select all 307 from the
   six existing monthly slots, preserving the 66 at the
   close or first session. Include their original preceding
   ordinary controls only where already selected. Inspect
   other original entries for the same securities solely
   as independent activity controls. Freeze the selection
   before opening actual minute data. No current codes for
   missing historical codes.
2. Check public metadata, license, immutable commit,
   source paths, schema, sizes, date coverage and a direct
   path on the collection host first. No account, browser
   session, proxy, authentication, access workarounds or
   purchase. If that host has no network route, establish
   whether the same public files are directly accessible to
   the research machine. Treat a site refusal as a stop.
   Keep original files and first observation in a separate
   private folder with provider checksums. Do not use remote
   dataset code or a pickle loader. Test one security at
   a time at first. Freeze the file list and storage budget
   separately before any full sample. No other symbols.
3. Only the original development dates through 2020 may
   enter a minute comparison. Use symbol, venue, timestamp
   and volume only. Keep any bundled bytes for other dates
   unanalysed, without opening price, return or holdout
   access. Inspect clock labels, missing, zero and duplicate
   minutes separately. Match the original daily quantity
   exactly without tolerance, fitted scale or interpolation.
   Assess positive volume strictly before the stated restart,
   at its boundary and after it. A missing bar proves no
   suspension. A positive minute never certifies an
   executable opening price.
4. Conda deepstock only. Keep the existing withheld opens,
   admission decisions and delivery uncertainty. No new
   source subscription, trial, score, ledger, trading action
   or change to the existing collections.
