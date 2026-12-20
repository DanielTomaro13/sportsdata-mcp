# LoL Esports API Documentation

Reference for **`esports-api.lolesports.com/persisted/gw`** — Riot Games' official
League of Legends Esports persisted gateway API powering [lolesports.com](https://lolesports.com).
Covers every official tier-one and regional circuit globally: **Worlds**, **MSI**,
**LEC**, **LCS**, **LCK**, **LPL**, **LTA**, **PCS**, **VCS**, **CBLOL**, **LLA**, and
affiliated regional leagues. Live-verified **2026-12-20** across all six endpoints.

> **Unofficial / undocumented public web gateway.** This is the JSON API behind
> lolesports.com, not a formal developer portal API. Routes and the public frontend
> API key have been stable for years, and the spec includes an environment variable
> override in case Riot rotates the key.

## Host & Auth

| Setting | Value |
|---|---|
| **Base URL** | `https://esports-api.lolesports.com/persisted/gw` |
| **Auth Header** | `x-api-key: 0TvQnueqKa5mxJntVWt0w4LpLfEkrV1Ta8rQBb9Z` (bundled public web key) |
| **Env Override** | `LOLESPORTS_API_KEY` (optional — overrides the bundled public key if it rotates) |
| **User Setup Required** | **None** (`requires_user_key: false`) |
| **Locale Param** | `hl` query parameter on every endpoint (defaults to `"en-US"`) |

The public frontend API key is embedded in lolesports.com's JavaScript bundle and
shipped as the spec's literal fallback, so `lolesports.*` works immediately out of the
box inside the `free` preset. If Riot ever rotates that key and calls start returning
`401` or `403`, set `LOLESPORTS_API_KEY` (or a `secrets:` entry in config) to the
new value without changing any spec files.

## ID Model & Discovery Workflow

Every league and tournament in Riot's gateway uses an **18-digit numeric string** ID
rather than a slug — passing `"lec"` or `"worlds"` to `leagueId` does not resolve a
league. Team filtering on `lolesports_teams`, by contrast, takes a **slug** (`"t1"`,
`"g2-esports"`, `"fnatic"`, `"natus-vincere"`).

```
lolesports_leagues()
  └─ leagueId (e.g. "98767991302996019" = LEC, "98767975604431411" = Worlds)
       ├─ lolesports_tournaments(leagueId)  → tournamentId (e.g. "117682497222311222")
       │    └─ lolesports_standings(tournamentId)  → stages, rankings & bracket matches
       └─ lolesports_schedule(leagueId, pageToken?) → matches + pages.older / pages.newer

lolesports_live()            → matches currently inProgress worldwide
lolesports_teams(id="t1")    → team metadata, homeLeague & active player roster
```

Notable stable `leagueId` seeds (verified live 2026-12-20):

| League | Region | `leagueId` |
|---|---|---|
| **Worlds** | `INTERNATIONAL` | `98767975604431411` |
| **MSI** | `INTERNATIONAL` | `98767991325878492` |
| **LEC** | `EMEA` | `98767991302996019` |

Always call `lolesports_leagues` to discover the current full catalogue (LCK, LPL,
LTA, PCS, VCS, Challengers leagues, etc.).

## Tools

### `lolesports.reference`

| Tool | Group | Capabilities | What It Returns |
|---|---|---|---|
| `lolesports_leagues` | `lolesports.reference` | `sport.competitions_list` | All official LoL Esports leagues with numeric string `id`, `slug`, `name`, `region`, logo URL and display priority. |
| `lolesports_tournaments` | `lolesports.reference` | `ref.seasons` | All tournament splits and championships for a `leagueId`, with `id` (`tournamentId`), `slug`, `startDate` and `endDate`. |
| `lolesports_teams` | `lolesports.reference` | `ref.teams`, `ref.players` | Team directory with `code`, `homeLeague`, `status` and embedded `players[]` roster. **~1.5 MB unfiltered** — pass `id` slug whenever possible. |

### `lolesports.matches`

| Tool | Group | Capabilities | What It Returns |
|---|---|---|---|
| `lolesports_schedule` | `lolesports.matches` | `sport.fixtures_by_date`, `sport.match_score` | Match schedule (completed, live and upcoming) with series scores, team W-L records, `blockName`, `strategy` (`bestOf` 1/3/5) and `pages.older`/`pages.newer` cursors. |
| `lolesports_live` | `lolesports.matches` | `sport.in_play`, `sport.match_score` | Matches currently in progress across all leagues with live series scores and stream metadata. Returns `events: []` cleanly between broadcasts. |
| `lolesports_standings` | `lolesports.matches` | `stats.ladder` | Full stage-by-stage standings for a `tournamentId`: regular-season group tables (`rankings`) and playoff bracket trees (`matches` with `previousMatchIds`). |

## Response Shapes, Quirks & Gotchas

| Quirk / Symptom | What Is Happening & How to Handle It |
|---|---|
| **Universal `{"data": ...}` envelope** | Every endpoint wraps its payload under a top-level `data` key (`data.leagues`, `data.schedule`, `data.standings`, `data.teams`). |
| **`lolesports_tournaments` extra list wrapper** | Returns `{"data": {"leagues": [{"tournaments": [...]}]}}` — unwrap `data.leagues[0].tournaments`, not `data.tournaments`. |
| **`lolesports_teams` is ~1.5 MB unfiltered** | Calling `lolesports_teams` with no `id` returns every historical and `archived` team worldwide, including `TBD` placeholder entries (`slug: "tbd"`). Always pass `id` with a team slug (e.g. `t1`, `g2-esports`, `fnatic`) when looking up specific teams, or cap response size via `providers.lolesports.max_response_bytes`. |
| **`lolesports_standings` double nesting** | Standings are nested inside `data.standings[0].stages[].sections[]`. Regular-season sections expose `rankings[]` (ordered by `ordinal`) and/or `matches[]`; playoff bracket sections link rounds via `previousMatchIds`. |
| **Cursor-only schedule pagination** | `lolesports_schedule` does not accept dates or page numbers. To walk backwards or forwards through a split, pass `data.schedule.pages.older` or `data.schedule.pages.newer` back into `pageToken`. |
| **Empty `lolesports_live` response** | `{"data": {"schedule": {"events": []}}}` is the normal response whenever no Riot broadcast is currently live — treat it as zero active matches, not a broken feed. |
| **Numeric strings, not ints** | `leagueId`, `tournamentId`, `match.id`, and `team.id` are 18-digit integers serialized as JSON strings to prevent 64-bit IEEE-754 precision loss in JavaScript. Keep them as strings. |
| **Non-match schedule entries** | `data.schedule.events[]` can contain `type: "show"` (broadcasts/ceremonies) alongside `type: "match"`. Check `event.type == "match"` before reading `event.match.teams`. |
| **Series format (`strategy`)** | `match.strategy` reports `{type: "bestOf", count: 1|3|5}` and each team carries `result.gameWins` (maps won in the series) alongside `record.{wins, losses}` (split record). |

## Cross-Provider Comparison

LoL Esports joins `opendota` and `pandascore` on the shared esports capability tags,
enabling cross-title queries via `list_tools_by_capability`:

- **`sport.competitions_list`** — `lolesports_leagues` sits alongside `opendota_leagues`
  and bookmaker competition trees (`sportsbet`, `tab`, `pinnacle`, `betfair`, etc.) that
  price League of Legends series markets.
- **`sport.fixtures_by_date` / `sport.match_score`** — `lolesports_schedule` pairs with
  `opendota_pro_matches` and `pandascore` match feeds to answer "what esports matches
  are on today and what are the series scores?".
- **`sport.in_play`** — `lolesports_live` provides the authoritative official live-match
  status alongside live sportsbook odds feeds.
- **`stats.ladder`** — `lolesports_standings` exposes group tables and playoff brackets
  alongside traditional league standings across the catalogue.
- **`ref.teams` / `ref.players`** — `lolesports_teams` provides Riot's official team
  codes, home leagues and active five-player rosters (top/jungle/mid/bottom/support).

Note that Riot's 18-digit numeric IDs are specific to LoL Esports and do not directly
join to PandaScore or bookmaker IDs — match across providers by team code/name and
scheduled UTC `startTime`.

## Not Modelled

- **Live in-game telemetry (`feed.lolesports.com/livestats/v1/window/{gameId}` and `/details/{gameId}`)** —
  hosted on a separate telemetry origin and keyed by per-map `gameId` with strict
  10-second timestamp-aligned polling rules. Not modelled on the `persisted/gw` gateway.
- **Editorial / VOD catalog endpoints** — media links rather than structured match data.
