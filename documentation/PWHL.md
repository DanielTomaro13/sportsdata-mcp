# PWHL (thepwhl.com) API Documentation

Reference for the **Professional Women's Hockey League (PWHL)** official web data
feed at **`lscluster.hockeytech.com/feed/index.php`** — the LeagueStat / HockeyTech
ModuleKit JSON API powering `thepwhl.com`. No signup, no geo-block, and no
user-supplied key required. Probed live 2026-12-20.

> **Why this exists alongside `nhl` and `espn`.** The [NHL provider](NHL.md) covers
> men's NHL games and rosters, and ESPN's hockey coverage centres on the NHL and
> college/international tournaments. This provider delivers official first-party PWHL
> seasons, franchises, full schedules, standings, skater/goalie leaderboards, and the
> live rolling scorebar directly from the league's HockeyTech backend.

## Contents

- [Host, auth and headers](#host-auth-and-headers)
- [ID model and workflow](#id-model-and-workflow)
- [Tools](#tools)
- [Response envelope and schema quirks](#response-envelope-and-schema-quirks)
- [Quirks, units and gotchas](#quirks-units-and-gotchas)
- [Cross-provider comparison](#cross-provider-comparison)
- [Not modelled](#not-modelled)

## Host, auth and headers

| | |
|---|---|
| **Base URL** | `https://lscluster.hockeytech.com` (all endpoints call `GET /feed/index.php`) |
| **Auth** | Public frontend query key (`static_query`, param `key`, default `"446521baf8c38984"`) |
| **Override env** | `PWHL_API_KEY` (optional — overrides the bundled public frontend key if it ever rotates) |
| **User key needed?** | No (`requires_user_key: false` — included in the `free` preset) |
| **Headers** | `User-Agent: sportsdata-mcp (+https://github.com/DanielTomaro13/sportsdata-mcp)`, `Accept: application/json` |
| **Rate limit** | Default 4 requests/sec with automatic 429/5xx retry |

The query parameter `key=446521baf8c38984` is the public web-client key embedded in
`thepwhl.com`'s own HockeyTech widgets. The spec ships it as a literal fallback so
every tool works out of the box with zero configuration; if the league ever rotates the
public frontend key, set `PWHL_API_KEY` in your environment (or `secrets:` config) to
override it without editing the spec.

Every endpoint sends fixed ModuleKit query defaults automatically:
`feed=modulekit`, `client_code=pwhl`, `fmt=json`, plus the endpoint's `view` (and
`stat`/`type` for `statviewtype` tables). Callers only need to pass `season_id`,
`limit`, or scorebar window parameters.

## ID model and workflow

```
pwhl_seasons                            → SiteKit.Parameters.season_id (active season)
                                          SiteKit.Seasons[].season_id (e.g. "5" = 2024-25 Reg, "11" = 2026-27 Reg)
     ├─ pwhl_teams(season_id)           → SiteKit.Teamsbyseason[].id ("1"=BOS, "2"=MIN, "3"=MTL, ...)
     ├─ pwhl_schedule(season_id)        → SiteKit.Schedule[] (home_team / visiting_team join to team id)
     ├─ pwhl_standings(season_id)       → SiteKit.Statviewtype[] (filter for rows with team_id)
     ├─ pwhl_top_scorers(season_id)     → SiteKit.Statviewtype[] (skater leaderboard, player_id)
     └─ pwhl_top_goalies(season_id)     → SiteKit.Statviewtype[] (goalie leaderboard, player_id)

pwhl_scorebar(days_back, days_ahead)    → SiteKit.Scorebar[] (rolling live/recent/upcoming window around today)
```

Start with `pwhl_seasons` to find the active `season_id` (reported both at
`SiteKit.Parameters.season_id` and at the top of `SiteKit.Seasons[]`). Note that
pre-season, regular season, and playoff phases each receive distinct `season_id`
values — for example, `season_id=5` is the completed **2024-25 Regular Season** (the
default seed across tools), `season_id=10` is the **2026-27 Pre-Season**, and
`season_id=11` is the **2026-27 Regular Season**.

## Tools

### `pwhl.hockey`

| Tool | Group | Capabilities | What it returns |
|---|---|---|---|
| `pwhl_seasons` | `pwhl.hockey` | `ref.seasons` | Every PWHL season (pre-season, regular season, playoffs) with `season_id`, start/end dates and active season pointer (~2 KB) |
| `pwhl_teams` | `pwhl.hockey` | `ref.teams` | All franchises for a `season_id` with numeric `id`, full name, city, 3-letter `code`, nickname, division and logo URL (~2 KB) |
| `pwhl_schedule` | `pwhl.hockey` | `sport.fixtures_by_date`, `sport.match_score` | Full-season game schedule and final scores for a `season_id` (~175 KB) |
| `pwhl_standings` | `pwhl.hockey` | `stats.ladder` | League standings table for a `season_id` with wins, losses, OT losses, points and clinch prefixes (~10 KB) |
| `pwhl_top_scorers` | `pwhl.hockey` | `stats.leaders_season`, `stats.player_season` | Top skater scoring leaders for a `season_id` (configurable `limit`, default 20) |
| `pwhl_top_goalies` | `pwhl.hockey` | `stats.leaders_season`, `stats.player_season` | Top goaltending leaders for a `season_id` (configurable `limit`, default 20) |
| `pwhl_scorebar` | `pwhl.hockey` | `sport.match_score`, `sport.in_play`, `sport.fixtures_by_date` | Rolling scoreboard window around today (`numberofdaysback` / `numberofdaysahead`, default 7 each) |

`pwhl_seasons` is placed first in `pwhl.hockey` so `doctor` and `coverage` probe a
fast (~2 KB), schedule-independent endpoint with zero required caller parameters.

## Response envelope and schema quirks

Every response shares HockeyTech's `SiteKit` envelope:

```json
{
  "SiteKit": {
    "Parameters": { "feed": "modulekit", "view": "...", "client_code": "pwhl", "fmt": "json", "league_id": "1", "season_id": "5" },
    "<ViewKey>": [ ... ]
  }
}
```

Watch the exact `<ViewKey>` casing for each tool:

- `pwhl_seasons` → `SiteKit.Seasons`
- `pwhl_teams` → `SiteKit.Teamsbyseason` (capital `T`, lowercase `byseason`)
- `pwhl_schedule` → `SiteKit.Schedule`
- `pwhl_standings` / `pwhl_top_scorers` / `pwhl_top_goalies` → `SiteKit.Statviewtype`
- `pwhl_scorebar` → `SiteKit.Scorebar`

## Quirks, units and gotchas

| Symptom | Cause |
|---|---|
| **`KeyError: 'team_id'` on `pwhl_standings`** | `SiteKit.Statviewtype[0]` is a **section header row** (`{"repeatheader": 1, "name": "PWHL"}`), NOT a team. Always filter `Statviewtype` for items containing `"team_id"` (or skip items where `repeatheader` is present). |
| **Team names start with `x - ` in standings** | HockeyTech prefixes playoff clinch indicators directly onto `name` (e.g. `"x - Montréal Victoire"`). Use `city` + `nickname` or `team_code` for clean joins. |
| **All numeric values are strings** | IDs, goal counts, wins, points, ages and save percentages arrive as JSON strings (`"19"`, `"37"`). Cast before sorting or arithmetic. |
| **`weight` is `"0"` on player rows** | The PWHL does not publish player weights in HockeyTech feeds, so `weight` is routinely `"0"`; heights arrive as imperial strings such as `"5'11\""`. |
| **PascalCase vs snake_case keys** | `pwhl_scorebar` uses PascalCase (`ID`, `SeasonID`, `Date`, `GameDate`, `GameDateISO8601`) whereas `pwhl_schedule` uses snake_case (`id`, `game_id`, `season_id`, `date_played`, `date_with_day`). |
| **Empty `Scorebar` list** | Expected during the off-season or quiet breaks outside the `numberofdaysback`/`numberofdaysahead` window. Use `pwhl_schedule` with a `season_id` for full-season queries. |
| **Schedule teams are numeric IDs** | `home_team` and `visiting_team` in `pwhl_schedule` are string IDs (`"6"`, `"1"`); resolve them against `pwhl_teams` (`Teamsbyseason[].id`). |

## Cross-provider comparison

- **`stats.ladder`** — `pwhl_standings` joins `nhl_standings` for side-by-side women's
  and men's North American pro hockey tables, alongside football, basketball and AFL
  ladders across the server.
- **`stats.leaders_season` / `stats.player_season`** — `pwhl_top_scorers` and
  `pwhl_top_goalies` mirror `nhl_skater_leaders` and `nhl_goalie_leaders`, giving
  parallel skater and goaltender leaderboards across both leagues.
- **`sport.match_score` / `sport.in_play` / `sport.fixtures_by_date`** — `pwhl_scorebar`
  and `pwhl_schedule` pair cleanly with `nhl_scores` and `nhl_schedule` (and bookmaker
  in-play feeds when PWHL markets are posted).
- **`ref.seasons` / `ref.teams`** — `pwhl_seasons` and `pwhl_teams` supply official
  HockeyTech IDs that are distinct from NHL and ESPN identifiers.

## Not modelled

- **Game play-by-play / game summary (`feed=gc`)** — uses a separate HockeyTech
  GameCenter feed grammar and requires live game IDs; the ModuleKit schedule, scorebar,
  standings and leaders cover the core season and live scoreboard workflows.
- **Individual team rosters / player career pages** — can be added later via additional
  ModuleKit views (`roster`, `player`) on the same `/feed/index.php` base.
