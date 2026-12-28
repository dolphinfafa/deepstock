# Earlier public listing originals on the quantitative computer

December 28, 2026 in China. **1,043 new files for
1,029 issuers** passed the [ordered retrieval checks](cn-monthly-listing-files-plan-20261228.md).
There are 1,043 distinct SHA-256 values and
2,508,186,569 bytes. With [391 retained versions](cn-monthly-listing-title-coverage-results-20261228.md)
this provides all 1,434 prior paths for a printed-name
review, with 13 issuer exceptions still apart. No
classification or eligibility follows from possession.

## Acquisition and interruption

The initial request started at 08:55:32 UTC. After
655 successful downloads there was one transport
interruption at 09:16:44 UTC, before receiving any
HTTP response on path 656. Both the native file and
the receipt were absent. The retained 655 reread with
the same 500-document prefix. The original ledger
was preserved. A separately registered connection
to that same address completed at 09:20:24 UTC.
This was the only additional attempt. The last
verified original arrived at 09:32:28 UTC. All
1,043 response receipts were verified in order.

| Path year | 2010 | 2011 | 2012 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Added PDFs | 56 | 60 | 30 | 44 | 133 | 146 | 294 | 75 | 77 | 128 |

## Receipt verification

On Windows under Conda deepstock run
`python -B -m scripts.capture_cn_monthly_listing_files --save`.
The [offline CLI](../../scripts/capture_cn_monthly_listing_files.py)
checks file receipts, historical exclusions, exact
order, size, original bytes and interruption history.
It makes no external request. All observations are
2026 archive reads. No assertion about past delivery,
financial outcome, investment, holdout or trading.

| Completed prefix | SHA-256 |
| --- | --- |
| 1 | `52ac9c682f6513605b068249e9ad85404f8ea27a3b959e53c4d58be07f5f822e` |
| 20 | `f30fa2e0f37f653c430e0366e7bdf6ea0d29450dd704badcd654c78541f636df` |
| 100 | `98150fe798c32909365bf44cc1d0eed3597f4cbc3766ed17a3f53754a7f213c5` |
| 250 | `126394d751dd287a2c9f86126d1bcbf59c091bedecd024b33400c14150dad4bb` |
| 500 | `e0b6456cd948a55948728b82b09a12b75f35a99a8cb5d47b0004d45dee4a5131` |
| 655 | `2b0de4adff645209750bf3eefd9949baf52ed83cfc68c3248774270216f2acc5` |
| 656 | `b4ae89fc4e6edcc3e123690946e7af7fc07138406863eae612a6ab59ac96e24a` |
| 750 | `f3ae7f09de69091c0df30a928636ddf298c613da35963b7cd64e127144d6c0e0` |
| 1043 | `520e8e6b48a89c9a2593913c9b9ce2a4b63d96a069f6f81c8cdd69ced7313478` |
