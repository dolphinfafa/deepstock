# Original mainland disclosure lookup

December 27, 2026. Prioritize the [fixed mainland sample](cn-prior-sources-plan-20261227.md).
Its 1,636 observations have 225 issuer codes, 450 prior interims
and 450 current interims, including two additional current dates.
There are 157 March, 140 June and 153 September pairs. The SHA-256
of the ordered input records is
`7d889910fc09ebb79127e2fe2bb2762c5b5b7fdbadf088677320326dc4d0a963`.

## Historical organization and coverage

- Recover issuer organization keys from verified public issuer,
  listing and suspension directories only. The preliminary inventory
  covers 190 codes. For the rest, use public date and form pages,
  prefer the date shared by the most unresolved issuers, then the
  earliest day of month and chronological order. Read complete page
  sets. Only a single matching organization on a development record
  supports an issuer request. Retain differences and missing records.
- For each verified issuer, start after the earliest prior fiscal
  period and end on the last selected cutoff, inclusive. Request all
  periodic categories checked in the [component inventory](cn-component-plan-20261226.md).
  Retain the whole interval, responses, identities, timestamps and
  hashes. Count changes, unrecognized titles and missing publications.
  Search only historical codes. No current company list can replace
  a historical identity. Use a single client and at least 1.25 seconds
  between requests. Stop on server rejection or incomplete responses.
  Keep the disk reserve. This step requests only public directories.
- Reconcile the entire population before any additional report
  retrieval. Treat the last visible version, the first and the
  provider's own day as distinct checks, retaining all ties. Use a
  strict cutoff. Collect nothing past December 2020. No changes to
  existing inputs, service level, controls or investment decisions.
