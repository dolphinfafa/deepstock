# Second-level halt comparison after the exact-clock check

December 27, 2026. The [operational scope](us-halt-coverage-plan-20261227.md)
is unchanged. On the NYSE public page the main, American and
Arca historical tables have 77, 33 and 30 rows, respectively.
Two main-board keys have two versions. Local records tagged
NYSE, AMEX and NYSE Arca number 66, 30 and 30. The RSS stores
the fractional second. Raw clock strings match zero times
against the exchange downloads. We have not examined the
paired counts at a lower resolution.

1. Keep all rows and versions. Start with exact raw symbols,
   markets, dates and instants. Cross NYSE American with AMEX
   under an explicitly identified comparison only, without
   changing exchange labels. Do not classify Non NASDAQ as
   any of the three. Ignore issuer names for matching.
2. Test the source interval beginning at the displayed second
   and ending just before the next second. Report this as
   agreement to the displayed second, without presuming the
   display is truncated. Exclude other seconds. Preserve the
   two timestamps, repeated matches and unpaired classes.
   Compare unique keys and the individual original rows.
3. Check when a source halt has the same second and date at
   that market but a different printed symbol. Keep these
   observations as diagnostics only. Never fill from a partial
   match, ticker transformation, inferred listing or nearby
   second. Report news, regulatory, corporate and LULD labels
   separately. A later news update can retain an earlier key in
   the feed. Compare versions and reasons independently.
4. Check resumed trading date and displayed time only on common
   events, under the same two resolutions. Compare to every
   available update and to the last reported version by the
   end of the audit window. Keep empty fields and references
   to a subsequent halt separate. A future resumption on an
   earlier alert is a schedule. A later update cannot establish
   a timely earlier receipt.
5. Use the saved public CSV versions and retained feed captures.
   The earlier 406 at the quantitative host does not count as
   an empty download. Page controls and independent data
   checks are required. No additional live poll, database
   write, price, strategy, sealed sample or return.
