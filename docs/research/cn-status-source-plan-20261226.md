# Independent daily status check

December 26, 2026. The Tushare daily ST endpoint declined the
[development probe](cn-vintage-plan-20261226.md) with code 40203.
Stop that endpoint on this host. Keep the successful income requests
and all existing archives separate. No access upgrade is required.

The [BaoStock daily API](https://www.baostock.com/mainContent?file=stockKData.md)
has explicit trading and ST flags. A public client probe on four known
exception issuers returned 2,674, 2,580, 2,379 and 2,530 dated records with
both flags. Include those four in the report. They were deliberately
chosen to test the data contract. The first extraction used no price,
return or name field. No agreement rates have been calculated.

## Fixed comparison

- Use the 3,086 original development listings and both prior continuous
  exchange codes. Request January 2010 through December 2020 only.
  For the two documented continuous changes keep the historical code,
  the later internal key and both responses. Compare both when they
  overlap. Use the code in force on the date for a strict comparison.
  Never join a former and a subsequent listing across a delisting.
- Read only date, code, trade status and ST status. Verify the field
  order, identity, dates, unique sessions and flags. Preserve empty
  histories, missing values, disagreements, extra dates, dates outside
  listing bounds and unavailable dates. Fail on an incomplete call or
  unknown response schema. Pin all responses and the [client](https://pypi.org/project/baostock/0.9.4/).
  Use one connection and respect the [service limits](https://www.baostock.com/blacklist).
  The client is confined to research capture on the server.
- Compare the full span of 6,313,226 listed development security-days,
  with unknown treatment days, listing days and the 108 cutoffs shown
  separately. Report positive and negative ST flags, missing evidence
  and disagreement in both directions. Check for disagreement even
  where the original name history is marked known.
- Reconcile trade status with quoted sessions, confirmed halts, listing
  suspensions and disputed openings. A daily trading flag cannot establish
  the time of the first executable price. Never infer a normal security
  from absence or zero turnover from a missing row.
- This is secondary retrospective evidence. It cannot establish the
  publication history or prove that two distributors use independent
  upstream sources. Preserve both classifications and original inputs.
  No changes to the C1 registration, admissions, strategy masks,
  performance measurements, schedules or sealed records.
