# How long the local SEC exhibit reader took

December 27, 2026. Reading the existing 200 original 8-Ks and
263 exhibits took **36.1 to 36.5 seconds per pass** on the
quantitative workstation. Each pass reproduced every event and
the original extraction digest. The longest single local read,
including checks, was 1.232 seconds. These numbers start with
the original bytes already on disk. They cannot measure receipt,
availability of a distribution service or historical decision time.

## Serial measurements

Follow the [fixed procedure](us-exhibit-timing-plan-20261227.md).
The three orders use the same [200-event population](us-exhibit-only-results-20261227.md)
with the first 73 entries moved to the end in the third pass.
The original and repeated readings share the machine and filesystem
cache. No cache flush or timing-based event selection occurred.

| Order | Elapsed seconds | Process CPU seconds | Median per event, ms | p95, ms | Maximum, ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 36.109 | 36.016 | 99.151 | 551.861 | 1,232.227 |
| Reversed | 36.325 | 36.219 | 99.199 | 562.956 | 1,200.243 |
| Rotated | 36.445 | 36.328 | 97.080 | 569.944 | 1,203.800 |

Each timed read verifies primary and exhibit receipts, opens,
decompresses and authenticates the files, reads the HTML, checks
the available earnings locations, and constructs the evidence
digest. The two position readers run only where the original
procedure reaches them. Durations exclude imports, initial
selection, the subsequent comparison to the fixed archive,
periodic reports, downloads, remote processing and all prices.

| Longest of three for each event | Events | Median, ms | p95, ms | Maximum, ms |
| --- | ---: | ---: | ---: | ---: |
| All | 200 | 100.383 | 569.944 | 1,232.227 |
| No dated cell | 109 | 63.738 | 275.091 | 409.607 |
| Dated, without a verified pair | 47 | 97.928 | 555.664 | 696.962 |
| Verified pair on an attachment | 44 | 384.176 | 1,057.948 | 1,232.227 |
| No attachment | 2 | 3.832 | 4.215 | 4.215 |
| One attachment | 140 | 91.898 | 600.142 | 1,083.473 |
| Two attachments | 52 | 112.644 | 561.180 | 1,232.227 |
| Three attachments | 5 | 232.824 | 303.702 | 303.702 |
| Four attachments | 1 | 124.644 | 124.644 | 124.644 |

Group by extraction and by count separately. Quantiles use the
nearest rank. Each group retains every failure. The 44 paired
observations include cases that fail the independent
[prior-filing review](us-prior-only-results-20261227.md).

## What this says about operational feasibility

The separate [live pilot](us-results-delivery-results-20261227.md)
has 152 original results headers, with a maximum of 23 assigned
to one decision. Its minimum recorded interval was 114.084907
seconds. The first preflight correctly rejected the rounded
114.085 seconds in the earlier report. Used the original stored
interval before starting any timed pass.

The sum of the 23 largest per-event maxima from the historical
sample was 14.452642 seconds. The two samples differ. This
arithmetic comparison provides no bound for an actual queue,
missing files, other event types, peak resource contention, or an
outage. Prioritize complete receipt evidence and the unresolved
content before optimizing local parsing. Keep the original policy,
calendar, budget, delivery judgments and trials unchanged.

## Verify offline

On the quantitative host in the deepstock Conda environment,
reopen the saved duration receipt and verify it against all 200
ordinal digests. A fresh benchmark requires an explicit
`--measure` and has its own measured duration and digest.

```bash
python -B -m scripts.report_sec_exhibit_timing --replay 437e69c22fe3a2185964ba372a4293750087eda2f06ca18d651bf954561fe7f1
```
