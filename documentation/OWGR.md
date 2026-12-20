# OWGR (Official World Golf Ranking) Documentation

Reference for the **Official World Golf Ranking** (`apiweb.owgr.com/api/owgr`),
modelled by `src/sportsdata_mcp/specs/owgr.yaml`. OWGR is the governing weekly world
ranking system for men's professional golf, aggregating performance across recognized
tours worldwide over a rolling 104-week (two-year) window.

Probed live 2026-12-20. Provider id `owgr`, group `owgr.golf` (1 tool: `owgr_rankings`).

## Why OWGR is here

Until now, golf rankings in `sportsdata-mcp` lived behind **Data Golf**
(`datagolf_rankings`), which requires a paid `DATAGOLF_KEY` subscription and centers
around Data Golf's proprietary skill model rather than the official ranking formula.
OWGR exposes the official weekly standings directly over a public JSON endpoint with
**no API key, no authentication, and no geo-blocking** — bringing authoritative world
golf rankings into the `free` preset and providing the full official points ledger
(`pointsAverage`, `pointsTotal`, `pointsWon`, `pointsLost`, `divisorActual`,
`divisorApplied`, and week-over-week movement) for every ranked golfer.

## Authentication, host, and headers

- **Host:** `https://apiweb.owgr.com/api/owgr`
- **Auth:** None (`type: none`). No key, cookie, Origin, or Referer gate is required.
- **Headers:** Standard `Accept: application/json` and the default `sportsdata-mcp`
  `User-Agent`.
- **Rate limits & retries:** Default throttle `3 rps`, 30-second timeout, 2 retries on
  `429` and `5xx`.

## ID model and workflow

OWGR is a single-endpoint rankings surface. Every row in `rankingsList` embeds the
complete `player`, `country`, and `region` objects inline — there is no separate
lookup hop required to resolve player biographies or nationalities.

```
owgr_rankings (regionId=0, countryId=0, pageSize=100, pageNumber=1)
   └─ { totalNumberOfPages, totalNumberOfRankings, rankingsList: [
        { id, rank, isTied, lastWeekRank, endLastYearRank,
          pointsAverage, pointsTotal, pointsWon, pointsLost,
          divisorActual, divisorApplied, weekNumber, weekId, weekEndDate,
          player: { id, firstName, lastName, fullName, birthDate, gender, isAmateur,
            country: { id, name, iocCode, code2, code3,
              region: { id, name, code } } } }
      ] }
```

Typical workflows:

1. **Global top N:** Call `owgr_rankings` with `pageSize=100, pageNumber=1` (defaults
   keep `regionId=0` and `countryId=0`, meaning worldwide) to pull the top 100 players
   with exact averages, movement since last week (`lastWeekRank`), and movement since
   year-end (`endLastYearRank`).
2. **Deep pagination:** Read `totalNumberOfPages` and `totalNumberOfRankings` from the
   response envelope and increment `pageNumber` (`1`-based) to walk deeper into the
   world rankings.
3. **Country or region slice:** Because OWGR's standalone country and region catalogue
   routes return 404 HTML, discover numeric filter ids directly from an unfiltered page:
   read `player.country.id` (for example `237` = United States) or
   `player.country.region.id` (for example `6` = North America), then pass `countryId`
   or `regionId` back into `owgr_rankings`.

## Tool reference

| Tool | Group | Capabilities | What it returns |
|---|---|---|---|
| `owgr_rankings` | `owgr.golf` | `sport.rankings` | Paginated OWGR standings envelope `{rankingsList, totalNumberOfPages, totalNumberOfRankings}` with rank, tie flag, prior-week and prior-year-end ranks, average/total/won/lost points, actual vs applied event divisors, week metadata, and nested player/country/region objects |

This provider intentionally exposes **one focused tool** (`owgr_rankings`) rather than
padding the tool list with redundant aliases over the same route or unverified paths.

## Quirks, units, and gotchas

- **Zero means "all" for `regionId` and `countryId`:** Pass `0` (the default) for
  unfiltered global rankings. Passing a string country code such as `"USA"` or `"US"`
  will fail — both filters take OWGR's internal integer ids (`237` for USA, `6` for
  North America).
- **`pointsLost` is negative:** In the live payload, `pointsLost` is a negative float
  (for example `-612.971`), representing points decayed out of the rolling 104-week
  window, while `pointsWon` and `pointsTotal` are positive floats. Do not negate
  `pointsLost` a second time when reconciling point movements.
- **`divisorActual` vs `divisorApplied`:** OWGR computes `pointsAverage = pointsTotal /
  divisorApplied`. Under official OWGR rules, a golfer's divisor is clamped to a
  minimum of 40 and a maximum of 52 events over the rolling two-year window. Players
  with fewer than 40 starts have `divisorActual < 40` and `divisorApplied == 40`; heavy
  schedules with more than 52 starts cap `divisorApplied` at `52`.
- **Ties share a rank number:** When two golfers share an identical average, both rows
  carry the same integer `rank` with `isTied: true`, and the next rank skips a number.
- **Weekly publication cadence:** Rankings update once per week after Sunday finishes
  (check `weekNumber`, `weekId`, and `weekEndDate` on any row to confirm which ranking
  week the snapshot reflects).
- **1-based pagination:** `pageNumber` starts at `1`, unlike Spring REST APIs such as
  `wta` where pages are 0-based.
- **`birthDate` carries a midnight timestamp:** `player.birthDate` is formatted as
  `YYYY-MM-DDT00:00:00` without a timezone suffix.

## Cross-provider comparison

Tagged `sport.rankings` via `list_tools_by_capability`:

- **Golf (`owgr_rankings` vs `datagolf_rankings`):** OWGR is free, keyless, and
  reflects the official governing-body formula used for Major exemptions and Olympic
  qualification. Data Golf (BYO `DATAGOLF_KEY`) is a predictive strokes-gained skill
  rating that adjusts faster for LIV Golf starts and recent form. Comparing OWGR rank
  against Data Golf rank or sportsbook outright odds (`sport.event_markets`,
  `datagolf_outrights`) quickly highlights golfers whose market strength diverges from
  their official world standing.
- **Other `sport.rankings` providers:** Sits alongside `wta_rankings` (women's tennis)
  and `ncaa_rankings` (US college polls) as a keyless official ranking feed.

## Not modelled

Probed live on 2026-12-20 and confirmed dead (**404 HTML** pages, not JSON APIs):

- `/events/getEvents` — 404 HTML.
- `/rankings/getCountries` — 404 HTML (read `player.country.id` from `owgr_rankings`
  instead).
- `/rankings/getRegions` — 404 HTML (read `player.country.region.id` from
  `owgr_rankings` instead).

None of these broken routes are registered. If OWGR later publishes live JSON schedule
or tournament-detail routes, they can be added after live verification.
