# Departure source preflight

December 28, 2026 in China. Before any new requests, verify
[the 2024 decision sample](us-departure-source-plan-20261228.md)
under the prior H2 rule without outcomes. All 117 development
filings at 92 selected CIKs have 2024 filing days, including
a shared submission. Each CIK-day is unique.

| Input | SHA-256 |
| --- | --- |
| Public identities | `825fdf205937feab56d4b523a3de26f10f7780c87804c796ff690f9465e7023b` |
| Local development evidence | `41413c139f5a734d416b3e67bc954c370752d848c254522bfc27bca81a463805` |
| Entire prior 348-response collection | `428c4437d8fa41f0941468ec4b52895124cfec21bab297288c6548130657b6f7` |
| Four reused response digests | `a93fc4ad2e5193a949b1fa9abef7ba03c993cb4d9c7a12c598329a0681b5515f` |
| Sorted missing requests | `059b32b7aa19b264ec7af776b409ff7071c3ca208e96d49184206c4ed3ec46fb` |

The two complete prior pairs include both text and disclosure
responses covering those exact filing days. Retain them with
their original times even if individual fields are missing.
Use only the remaining 115 CIK-days for each endpoint. Each
query covers one day and one CIK with the prior filters. No
additional ticker search, taxonomy query or retry is needed.
Check whether any supporting text is found in the reported
section, elsewhere in the filing, or unverified. Compare the
printed taxonomy levels and simple occurrence of departures,
appointments and CEO or CFO titles. Keep evidence on different
filings separate and overlapping terms distinct.

On the server only, use [header authentication](https://massive.com/docs/rest/quickstart)
with the existing account for at most 230 read-only requests.
Keep 14 seconds between requests, a 45 second timeout, no
redirects and no pagination. Limit each response to 4 MiB,
the total to 128 MiB, and leave over 12 GiB free. Use a
new, isolated archive with a fixed prefix. Preserve an
ambiguous successful response separately for review and stop
on any refusal, truncation, schema issue or unexpected filer.
No secret in the archive. No changing plans, paid treatment,
historical inference about availability, new variant or
network requests on replay.
