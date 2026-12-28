# Four C1 suspensions that continued across trading days

December 28, 2026 in China. The four original daily
sequences show **27 intermediate exchange sessions**
with a halt flag and no quote. Each start has a quote
and an untimed halt. Each observed return has a quote
and a resumption flag. The [follow-up](cn-monthly-halt-returns-plan-20261228.md)
checks the original episodes without substituting a date
or clearing the opening status.

| Historical code | Start language | Intermediate days | Return day | Last positive minute on first day | Primary quantity matches both daily sources |
| --- | --- | ---: | --- | --- | --- |
| 000033.SZ | Dec 5, 2012 afternoon | 9 | Dec 19 | 11:30 | No |
| 002260.SZ | Apr 1, 2013 immediate, morning | 13 | Apr 23 | 11:08 | Yes |
| 600086.SH | Apr 1, 2013 at 13:00 | 2 | Apr 8 | 11:30 | Yes |
| 002089.SZ | Aug 6, 2013 at 13:00 | 3 | Aug 12 | 15:00 | Yes |

- 000033 discloses a [start that afternoon](https://static.cninfo.com.cn/finalpage/2012-12-05/61876093.PDF),
  [continuation on December 12](https://static.cninfo.com.cn/finalpage/2012-12-12/61897932.PDF)
  and [return on December 19](https://static.cninfo.com.cn/finalpage/2012-12-19/61924872.PDF).
  Both complete daily amounts agree with each other.
  The minute sum differs. Its last label cannot supply
  an exact start or return time.
- 002260's [first estimate](https://static.cninfo.com.cn/finalpage/2013-04-01/62311183.PDF)
  was April 10, followed by [April 17](https://static.cninfo.com.cn/finalpage/2013-04-10/62340439.PDF)
  and [April 24](https://static.cninfo.com.cn/finalpage/2013-04-17/62370305.PDF).
  The [April 23 return at the open](https://static.cninfo.com.cn/finalpage/2013-04-23/62403115.PDF)
  agrees with the observed daily schedule. A last label
  at 11:08 does not establish the precise interruption.
- 600086's [April 2 statement](https://static.cninfo.com.cn/finalpage/2013-04-02/62312419.PDF)
  confirms the previous afternoon's start and sets a
  time limit. The April 8 return is a daily observation.
  No independent clock in the selected filings.
- 002089's [initial statement](https://static.cninfo.com.cn/finalpage/2013-08-07/62912835.PDF)
  anticipated disclosure by August 13. Page one of the
  [August 10 board resolution](https://static.cninfo.com.cn/finalpage/2013-08-10/62924725.PDF)
  verifies both the August 6 13:00 start and the August 12
  opening return. The [contemporaneous publication](https://epaper.stcn.com/paper/zqsb/page/1/2013-08/10/B033/20130810B033_pdf.pdf)
  carries the same times. Despite the statement, one
  positive 15:00 minute remains after 11:30. Removing it
  breaks the primary sum against both daily totals.
  Keep the print and the inconsistency. It is insufficient
  evidence of executable trading during the interruption.

## Source limitations and replay

The [42 selected documents](cn-monthly-halt-continuations-results-20261228.md)
have 132 physical pages under each of two readers. Both
confirm the 16 operative or contextual text references.
Twenty-six documents contain none of the targeted terms.
One of those, 62924736, has no verified printed security
code in both readings. No clock is inferred from it.
The 000594 notice from May 29 explains an earlier halt
but provides no start for June 1. Both 002070 observations
refer back to July 30. Two 000585 returns mention 10:30
without the start.

In Conda deepstock run [the verifier](../../scripts/report_cn_monthly_halt_returns.py)
first with `--host quantitative` on Windows and then
`--host server` on the server. Both use the established
readers. Transfer the inventory and verified supplementary
reading packet before the server replay.

```bash
python -B -m scripts.report_cn_monthly_halt_returns --host quantitative --cache artifacts/takeover-20261224/filing-readers30/names --save
python -B -m scripts.report_cn_monthly_halt_returns --host server --cache artifacts/takeover-20261224/filing-readers30/names --save
```

Windows SHA-256 `ff3f0e993faf2b4cfd55f25c1dfa782d8d765805a3aaafb9bd251c0694226b29`.
Server SHA-256 `6420c83ab3ebffd2b46da8b686f95ec3740ef54ca0c04e53e89cb9f8586219fb`.
