# All 744 additional SEC originals verified on the collection machine

December 28, 2026 in China. The [preselected originals](us-periodic-linked-coverage-results-20261228.md)
cover 372 distinct pairs of 152 previously represented
registrants. Windows retained 646 original 10-Q and 98
original 10-K documents, with a unique verified response
version and a unique body SHA-256 for every document.
The existing 604 receipts remain separate. These are
1,348 original documents across the inventories, not
1,348 independent events. No new account or subscription
was used.

## Receipt checks

The [collection plan](us-periodic-linked-originals-plan-20261228.md)
kept the identified client serial. There were 744
distinct pre-request attempt records, 744 matching
receipts, no replacements and no repeat attempts.
The shortest interval between recorded attempt starts
was 1.603605 seconds. Attempt records precede the client
and measure neither actual wire latency nor server
arrival times. Verify caller order, HTTP status, exact
URL, document identity, original response, body hash,
complete HTML and the corresponding acceptance record
before each subsequent use. Raw text remains on the
quantitative computer.

| Verified prefix | Documents | SHA-256 |
| --- | ---: | --- |
| First quarterly pair | 2 | `f4ecec58203008081de817ad13a840fc04e2c1e8d2990a9fc811b8a54f451cdb` |
| First annual pair included | 4 | `e63d50d6cc452c06a34baa073760e76a4b23cba8f859e755be6ad13aa06d3cc6` |
| Initial batch | 40 | `2cde216839d73aef086ca405cd93eb84a465725fe3cf780b6816e7b86ccc8c33` |
| One pair per issuer and form | 400 | `d8e239d37016c7960998939f3ade1da437a2e0fcabf506eed2b902418708a18d` |
| Pause | 703 | `c827501d831398c74efb63df96ec9a7f321c0c662dff002a7dc8c0c481e22801` |
| Complete | 744 | `937f484731cd1d19d572743b71eb7c52d6e48ce2b97f7ff06696be2f2f2a8b60` |

The first attempt began at 07:25:56 UTC. Number 703
began at 07:52:58 and finished at 07:53:00. No attempt
began from 07:53 through 07:57 UTC. The 07:55 Nasdaq
task returned outside its polling window with zero
requests. Check the absence of competing processes,
active cooldown and low disk space before resuming.
After a second verification of the prefix, the next
41 requests started at 07:58:49 and finished by
08:00:11 UTC. A second offline pass reproduced the
complete receipt digest.

## Offline use only

Run `python -B -m scripts.capture_sec_periodic_linked_originals --stage 5 --save`
under Windows Conda deepstock. The [command](../../scripts/capture_sec_periodic_linked_originals.py)
cannot dispatch new requests. Preserve the existing
collection windows, original pairs, all 69 exclusions
and the locked holdout. Verification of a primary
does not establish that its fiscal period is comparable
or that it contains a full risk section. No similarity,
outcomes or trading data were examined.
