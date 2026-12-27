# SEC citation boundaries and the original punctuation

December 28, 2026 in China. **Seven of 33** departure
classifications include an explicit office and departure
link in the cited words of the original Item 5.02. Each
is a separate CFO filing. Three have explicit CFO language
also in an Exhibit 99. No CEO classification meets this
literal test. Position verification changes one same-span
result. It leaves all seven direct links intact.

## Locate the quote before examining the role

Use the [position review](us-departure-quote-positions-plan-20261228.md)
on the same 117 original development filings. Of 228
different questions within accession, 125 have a unique
complete normalized match in the section. Twelve match
only the body and 91 remain unverified. The body search
runs only when the selected section has no match.
Uniqueness is specific to that search domain. The 137
matches all have recoverable original boundaries, no
split expansions and no partial word endings. None has
a detected negative or conditional prefix crossing its
left edge before a departure word. Three have another
office in the adjacent part of a sentence.

| Row uses | Total | Exact section | Body only | Unverified | Same original span | Direct in section |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All classifications | 230 | 127 | 12 | 91 | - | - |
| Departure, CEO | 12 | 10 | 0 | 2 | 4 | 0 |
| Departure, CFO | 21 | 19 | 0 | 2 | 12 | 7 |

- The [earlier provider text](us-departure-disclosure-role-results-20261228.md)
  has 17 office and departure pairs in one span. In SEC
  text the count is 16. The only change is a CEO phrase
  divided by a line break in a citation used twice, once
  for the departure classification. Ignoring line breaks
  restores that co-occurrence. Keep both readings and count
  the same supporting passage only once per question.
- Among the 29 located departure uses, 28 contain the
  designated role, 21 include a departure word and 20
  contain both. Three have a negative and one a conditional
  marker in the same quoted interval. None of the seven
  direct intervals has either flag. Four of the seven
  filings have earlier news in the existing sample, one
  with earlier title reuse. No earlier matched office
  and departure in the same news span supports these
  seven. Absence in this fixed news set cannot establish
  novelty, identity, employer, event status or causation.

## Offline evidence

In Conda deepstock use the [source verifier](../../scripts/us_h2_quote_positions.py)
on the quantitative computer, then the [comparison](../../scripts/report_us_h2_quote_positions.py)
on the licensed server. The first offset write serialized
Python pairs into arrays. The validation caught a
data-type mismatch on reload. Store them as arrays in
memory and verify the identical receipt on reread. Keep
all offsets local. Transfer only the filing keys and
ordered comparison evidence. Each classified use must
refer to the same accession, question and prior result.
The original normalization checks letter and digit content.
It is insensitive to spacing and punctuation.

```bash
python -B -m scripts.us_h2_quote_positions --save
python -B -m scripts.report_us_h2_quote_positions --save
```

- Local offsets SHA-256 `9eb8ed707de18cafbb33cf6c1400440d8663792e7945f19f9eaa8deb4dfdc61a`.
- Comparison flags SHA-256 `21006c6234412c12f29627de661d322f152a572ec75d7d969dd431bedec3383e`.
- Joint check SHA-256 `44b02ed608bc8cfe438b71223696cb9b5b2fe07264583b9cb3b58e01d4826304`.

No new call, fee, role inference, event label, performance
read, trading decision or trial. Keep the original H2
failure, calendar limitation and sealed period unchanged.
