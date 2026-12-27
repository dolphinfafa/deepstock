# SEC management filing sample for source comparison

December 28, 2026 in China. The [source review](us-departure-source-plan-20261228.md)
keeps all 117 retained H2 development filings with a 2024 decision.
They cover 92 selected CIKs, all filed in 2024, with no duplicate
CIK-day. One filing has a different primary header issuer. The
archived SEC evidence for each selected issuer was checked locally,
including the original accession, day, body and Item 5.02 section.

| Existing SEC diagnostic | Filings |
| --- | ---: |
| Explicit CEO or CFO departure wording | 10 |
| Director wording without that role link | 15 |
| Appointment wording | 32 |
| Only disagreement triggers, all negated under the original check | 19 |
| Only termination triggers, all conditional under the original check | 7 |

Flags can overlap. Preserve the [existing context](us-departure-context-20261225.md)
and [H2 decision](sec-m3-development-20261224.md). These are textual
diagnostics. They do not establish that any particular person left.

On the quantitative computer, run the [sample check](../../scripts/report_us_departure_sample.py)
in Conda deepstock. Transfer only the ordered public key receipt to
the original licensed server. Run the [inventory](../../scripts/capture_us_departure_sources.py)
there. Both commands below are offline.

```bash
python -B -m scripts.report_us_departure_sample --save
python -B -m scripts.capture_us_departure_sources --inventory
```

Two exact CIK-days have previous coverage on both services.
The [preflight](us-departure-source-preflight-20261228.md) fixes
the remaining 230 date-specific requests. Review the actual
responses separately, including coverage and passage verification.
No change to links, thresholds, pilot selection or economic tests.
No access to the sealed period.
