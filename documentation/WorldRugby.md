# World Rugby API Documentation

Reference for **`api.wr-rims-prod.pulselive.com/rugby/v3`**, the official PulseLive REST API
powering [world.rugby](https://www.world.rugby/). No API key, no signup, and not
geo-blocked — every endpoint was verified live on 2026-12-20.

World Rugby is the international governing body for rugby union and rugby sevens. This
provider brings official Men's and Women's World Rugby Rankings (including full historical
snapshots by date), international and club match schedules/results, match-centre summaries
with lineups and officials, and the governing body's event and team catalogues into
`sportsdata-mcp`.

## Contents

- [Authentication & Required Headers](#authentication--required-headers)
- [ID Model & Typical Workflow](#id-model--typical-workflow)
- [Tools](#tools)
- [Response Shapes & Units](#response-shapes--units)
- [Quirks & Gotchas](#quirks--gotchas)
- [Cross-Provider Comparison](#cross-provider-comparison)

## Authentication & Required Headers

No API key or user credentials are required (`requires_user_key: false`, `auth: none`).
However, World Rugby's PulseLive edge enforces browser-origin headers. Every request from
this provider automatically sends:

| Header | Value |
|---|---|
| `Origin` | `https://www.world.rugby` |
| `Referer` | `https://www.world.rugby/` |
| `Accept` | `application/json` |
| `User-Agent` | Standard desktop Chrome UA |

If you reproduce a request manually with `curl`, include both `Origin` and `Referer` or
the gateway may refuse the call. The provider defaults to `4` requests per second with
retries on `429` and `5xx`.

## ID Model & Typical Workflow

World Rugby uses string identifiers across all resources. Older records carry numeric
strings (for example `"42"` for France, `"36"` for Ireland, `"39"` for South Africa,
`"37"` for New Zealand, `"2517"` for England Women), whereas newer records use UUID strings
(for example `"486c6920-46ee-4205-ae94-f75554a2b35c"`). Every entity also carries an
`altId` (or `matchAltId`) that is consistently a UUID.

```
worldrugby_rankings(type="mru"|"wru", date?)  → entries[].team.id, pts, pos, previousPos
worldrugby_events(pageSize, page)             → content[].id, label, sport, start/end
worldrugby_teams(pageSize, page)              → content[].id, sport, type, naming[].name
worldrugby_matches(startDate, endDate)        → content[].matchId
     └─ worldrugby_match_summary(matchId)     → match, teams[2] (lineups/scoring/cards), officials, motm
```

1. **Rankings snapshot or historical comparison**: Call `worldrugby_rankings` with
   `type="mru"` (Men's Rugby Union, 114 ranked nations) or `type="wru"` (Women's Rugby
   Union, 72 ranked nations). Pass `date="YYYY-MM-DD"` (for example `"2024-11-01"`) to
   retrieve the exact rankings table published on any historical date.
2. **Fixture discovery & match drill-down**: Call `worldrugby_matches` with `startDate`
   and `endDate` (`YYYY-MM-DD`) plus 0-based pagination (`page`, `pageSize`). Pass any
   `content[].matchId` string to `worldrugby_match_summary` for lineups, scoring events,
   disciplinary cards, officials, man of the match, and mascots.
3. **Reference catalogues**: Browse all 2,400+ tournaments with `worldrugby_events` and
   all 4,700+ national, club, and invitational teams with `worldrugby_teams`.

## Tools

All five tools live in the **`worldrugby.rugby`** group.

| Tool | Group | Capabilities | Returns |
|---|---|---|---|
| `worldrugby_rankings` | `worldrugby.rugby` | `sport.rankings` | Current or historical (`date`) Men's (`mru`) or Women's (`wru`) world rankings with `pts`, `pos`, `previousPts`, `previousPos`, and `effective` date. |
| `worldrugby_matches` | `worldrugby.rugby` | `sport.fixtures_by_date`, `sport.match_score` | Paginated (`pageInfo`, `content`) fixtures and results in a `startDate`–`endDate` window with venue, kickoff time, teams, scores, status, and competition metadata. |
| `worldrugby_match_summary` | `worldrugby.rugby` | `sport.match_detail`, `sport.lineups`, `ref.officials` | Single-match detail object containing `match`, two-element `teams` (`teamList`, `scoring`, `disciplinary`), `officials`, `motm`, and `mascots`. |
| `worldrugby_events` | `worldrugby.rugby` | `sport.competitions_list` | Paginated catalogue of World Rugby tournaments and series (`id`, `label`, `sport`, `start`, `end`, `eventStatus`, `winningTeam`, `rankingsWeight`). |
| `worldrugby_teams` | `worldrugby.rugby` | `ref.teams` | Paginated directory of national, club, and invitational rugby teams (`id`, `sport`, `type`, `country`, `countryCode`, `naming[]`). |

## Response Shapes & Units

- **Pagination**: `worldrugby_matches`, `worldrugby_events`, and `worldrugby_teams` wrap
  rows in `{pageInfo: {page, numPages, pageSize, numEntries}, content: [...]}`. Page
  indices are **0-based** (`page=0` is the first page).
- **Timestamps**: Kickoff, event, and ranking-effective timestamps are objects shaped like
  `{millis: 1793539800000, gmtOffset: 1.0, label: "2026-11-01"}`. `millis` is Unix epoch
  **milliseconds** (divide by `1000` for seconds).
- **Sport codes**: `mru` = Men's Rugby Union, `wru` = Women's Rugby Union, `mrs` = Men's
  Rugby Sevens, `wrs` = Women's Rugby Sevens. Note that `worldrugby_rankings` accepts
  only `mru` and `wru`.
- **Rating points**: `entries[].pts` and `entries[].previousPts` are full-precision floats
  (for example `90.57989255289209`); round to two decimals (`90.58`) when matching the
  public table on world.rugby.
- **Scores**: On `worldrugby_matches`, `scores` is a two-element list `[homeScore, awayScore]`
  aligned positionally with `teams[0]` and `teams[1]`.

## Quirks & Gotchas

| Quirk | What to watch out for |
|---|---|
| **`/team` uses `naming[]`, not `name`** | In `worldrugby_rankings`, `entries[].team` has top-level `name` and `abbreviation`. In `worldrugby_teams`, those fields do **not** exist at the top level — read `naming[-1].name` and `naming[-1].abbr` (historically versioned with `from`/`until`). |
| **Mixed string IDs (numeric & UUID)** | Never cast `matchId` or `team.id` to an integer. Legacy records use numeric strings (`"42"`) while newer fixtures and teams use UUIDs. Always treat IDs as opaque strings. |
| **Rugby union codes vs ISO-3166** | `abbreviation` and `countryCode` can differ and reflect rugby unions rather than sovereign ISO states: Ireland has `abbreviation: "IRE"` and `countryCode: "IRL"`, South Africa has `abbreviation: "RSA"` and `countryCode: "ZAF"`, and England uses `countryCode: "ENG"` (not `GBR`). |
| **Historical sentinel dates on `/event`** | Page 0 of `worldrugby_events` starts with historical/archive entries such as `"Hall of Fame"` dated `1800-01-01` (negative `start.millis`). Page forward or inspect `start.label` / `eventStatus` when browsing active tournaments. |
| **Match summary `teams` structure** | Top-level `teams` in `worldrugby_match_summary` is a 2-element list of `{teamList, scoring, disciplinary}` objects, whereas team identity metadata (name, abbreviation, country) sits inside `match.teams`. |

## Cross-Provider Comparison

- **`sport.rankings`**: `worldrugby_rankings` joins `wta_rankings` and `ncaa_rankings` as
  an official governing-body ranking table — with the rare bonus of arbitrary historical
  date snapshots via `date=YYYY-MM-DD`.
- **`sport.fixtures_by_date` & `sport.match_score`**: Complements bookmaker rugby union
  feeds (`sportsbet`, `tab`, `pinnacle`, `betfair`, `unibet`) and `espn` by pairing
  official World Rugby fixture schedules, `rankingsWeight` values, and confirmed results
  against market prices.
- **`sport.lineups` & `ref.officials`**: `worldrugby_match_summary` provides official
  starting lineups, scoring/disciplinary summaries, and match officials directly from the
  governing body. Team IDs are World Rugby / PulseLive IDs and do not match ESPN or
  bookmaker IDs; join across providers on team name, country code, and kickoff date.
